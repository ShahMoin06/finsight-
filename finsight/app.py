"""
FinSight — Core Flask REST API Gateway
Handles multi-period financial document processing, local text extraction,
and high-fidelity institutional PDF analytics report generation.
"""

import io
import os
import logging
import tempfile
import time
import uuid
from datetime import date
from flask import Flask, request, jsonify, send_file
from flask_cors import CORS
from werkzeug.exceptions import RequestEntityTooLarge
from xml.sax.saxutils import escape as xml_escape

from reportlab.lib.pagesizes import letter
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, HRFlowable
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib import colors

import core.pdf_parser as pdf_parser
from core.llm_extractor import extract_financials
from core.ratio_engine import compute_ratios, statements_complete
from core.red_flag_engine import detect_red_flags
from core.summary_generator import generate_summary
from core.scoring import altman_z, dupont, health_score
from core.sample_data import demo_financials
from utils.thresholds import ratio_status_label, ratio_status_color, ratio_status_class

logging.basicConfig(level=logging.INFO, format='%(asctime)s [%(levelname)s] %(name)s: %(message)s')
logger = logging.getLogger("FinSightAPI")

# ── Configuration (12-factor: everything overridable from the environment) ──
MAX_UPLOAD_MB = int(os.environ.get("FINSIGHT_MAX_UPLOAD_MB", "40"))
CORS_ORIGINS = os.environ.get("FINSIGHT_CORS_ORIGINS", "http://localhost:3000,http://127.0.0.1:3000").split(",")
UPLOAD_FOLDER = os.environ.get("FINSIGHT_UPLOAD_DIR") or os.path.join(tempfile.gettempdir(), "finsight_uploads")
os.makedirs(UPLOAD_FOLDER, exist_ok=True)

app = Flask(__name__)
app.config["MAX_CONTENT_LENGTH"] = MAX_UPLOAD_MB * 1024 * 1024
CORS(app, resources={r"/api/*": {"origins": [o.strip() for o in CORS_ORIGINS if o.strip()]}})


def _safe_upload_path(prefix: str) -> str:
    """Server-chosen temp name: the client's filename never reaches the filesystem
    (prevents path traversal such as '../../app.py' and name collisions)."""
    return os.path.join(UPLOAD_FOLDER, f"{prefix}_{uuid.uuid4().hex}.pdf")


def _is_pdf(file_storage) -> bool:
    """Check the magic bytes, not just the extension."""
    head = file_storage.stream.read(5)
    file_storage.stream.seek(0)
    return head == b"%PDF-"


@app.errorhandler(RequestEntityTooLarge)
def _too_large(_e):
    return jsonify({"valid": False, "error": f"File exceeds the {MAX_UPLOAD_MB} MB upload limit."}), 413


def _ratios_to_dict(computed_metrics) -> dict:
    if hasattr(computed_metrics, "to_dict") and callable(computed_metrics.to_dict):
        return computed_metrics.to_dict()
    if isinstance(computed_metrics, dict):
        return computed_metrics
    if hasattr(computed_metrics, "__dict__"):
        return {k: v for k, v in vars(computed_metrics).items() if v is not None}
    return {}


def _count_populated_fields(period) -> int:
    """Count non-null line items across all statements for a period."""
    if period is None:
        return 0
    total = 0
    for block in (
        period.income_statement,
        period.balance_sheet,
        period.cash_flow,
    ):
        total += sum(1 for v in block.model_dump().values() if v is not None)
    return total


def extract_financials_with_retry(parsed_doc, company_name: str, sector: str):
    """
    Gemini extraction with app-level retry for rate limits (429 / ResourceExhausted).
    Primary backoff also runs inside llm_extractor._generate_with_retry.
    """
    max_attempts = 3
    base_delay = 2

    for attempt in range(1, max_attempts + 1):
        try:
            return extract_financials(parsed_doc, company_name=company_name, sector=sector)
        except RuntimeError as e:
            msg = str(e).lower()
            is_rate_limit = any(
                token in msg
                for token in ("429", "503", "overloaded", "resource exhausted", "quota")
            )
            if not is_rate_limit or attempt == max_attempts:
                raise
            delay = base_delay * (2 ** (attempt - 1))
            logger.warning(
                f"Extraction rate-limited (attempt {attempt}/{max_attempts}). "
                f"Retrying in {delay}s…"
            )
            time.sleep(delay)


def _flags_to_payload(risk_report) -> list[dict]:
    raw_flags = getattr(risk_report, "flags", []) or []
    return [
        {
            "priority": getattr(f, "priority", "LOW"),
            "category": getattr(f, "category", ""),
            "title": getattr(f, "title", ""),
            "description": getattr(f, "description", ""),
        }
        for f in raw_flags
    ]


def build_analysis_payload(financials, doc_stats: dict, company_name: str, sector: str) -> dict:
    """Ratios → flags → scores → narrative, shared by the live and demo endpoints."""
    current_period = financials.current_period
    prior_period = financials.prior_period

    current_ratios = compute_ratios(current_period)
    prior_ratios = compute_ratios(prior_period) if prior_period else None

    risk_report = detect_red_flags(financials, current_ratios=current_ratios)
    narrative = generate_summary(financials, current_ratios, prior_ratios, risk_report)

    ratios_dict = _ratios_to_dict(current_ratios)
    ratios_prior_dict = _ratios_to_dict(prior_ratios) if prior_ratios else None
    flags_payload = _flags_to_payload(risk_report)

    complete = statements_complete(current_period)
    ratio_count = len(ratios_dict)
    extracted_fields = _count_populated_fields(current_period)
    if ratio_count == 0:
        logger.warning(
            f"Zero ratios computed — populated extraction fields: {extracted_fields}, "
            f"statements_complete={complete}, financial_pages={doc_stats.get('financial_pages')}"
        )

    health = health_score(current_ratios, high_flags=risk_report.high_count)
    health_prior = health_score(prior_ratios) if prior_ratios else None

    return {
        "status": "success",
        "metadata": {
            "company_name": financials.company_name or company_name,
            "sector": financials.sector or sector,
            "reporting_period": current_period.reporting_period,
            "prior_period": prior_period.reporting_period if prior_period else None,
            "unit": current_period.unit,
            "currency": current_period.currency,
            "extraction_confidence": financials.extraction_confidence,
            "extraction_date": financials.extraction_date or date.today().isoformat(),
            "notes": financials.extraction_notes,
        },
        "data_quality": {
            **doc_stats,
            "statements_complete": complete,
            "ratios_computed_count": ratio_count,
            "has_prior_period": prior_period is not None,
            "insufficient_data": ratio_count == 0,
            "extracted_fields_count": extracted_fields,
        },
        "ratios": ratios_dict,
        "ratios_prior": ratios_prior_dict,
        "scores": {
            "health": health.to_dict(),
            "health_prior": health_prior.to_dict() if health_prior else None,
            "altman_z": altman_z(current_period).to_dict(),
            "altman_z_prior": altman_z(prior_period).to_dict() if prior_period else None,
            "dupont": dupont(current_ratios).to_dict(),
        },
        "financials": {
            "current": current_period.model_dump(),
            "prior": prior_period.model_dump() if prior_period else None,
        },
        "red_flags": flags_payload,
        "risk_profile": {
            "high_severity_count": risk_report.high_count,
            "medium_severity_count": risk_report.medium_count,
            "low_severity_count": risk_report.low_count,
            "key_concerns": [f"[{f['priority']}] {f['title']}: {f['description']}" for f in flags_payload],
        },
        "narrative_reports": {
            "executive_summary": narrative.executive_summary,
            "liquidity_commentary": narrative.liquidity_commentary,
            "profitability_commentary": narrative.profitability_commentary,
            "leverage_commentary": narrative.leverage_commentary,
            "cash_flow_commentary": narrative.cash_flow_commentary,
            "yoy_commentary": narrative.yoy_commentary,
            "full_formatted_text": narrative.full_text,
        },
        "summary": narrative.executive_summary,
    }


def _doc_stats(parsed_doc) -> dict:
    return {
        "financial_pages": len(parsed_doc.financial_pages),
        "total_pages": parsed_doc.total_pages,
        "context_chars": len(parsed_doc.full_text),
        "extraction_mode": parsed_doc.extraction_mode,
        "vision_pages": len(parsed_doc.visual_pages),
    }


def _uploaded_pdf():
    """Return (file, error_response). Rejects missing, non-PDF and spoofed uploads."""
    file = request.files.get('file')
    if file is None or not file.filename:
        return None, (jsonify({"valid": False, "error": "No file uploaded."}), 400)
    if not file.filename.lower().endswith('.pdf') or not _is_pdf(file):
        return None, (jsonify({"valid": False, "error": "Only PDF files are accepted."}), 400)
    return file, None


@app.route('/api/v1/health', methods=['GET'])
def health_check():
    return jsonify({
        "status": "healthy",
        "timestamp": date.today().isoformat(),
        "engine": "gemini-2.5-flash",
        "llm_configured": bool(os.environ.get("GEMINI_API_KEY")),
        "demo_available": True,
    }), 200


@app.route('/api/v1/validate', methods=['POST'])
def validate_upload():
    """Pre-flight PDF check: format, financial page detection, minimum text."""
    file, error = _uploaded_pdf()
    if error:
        body, code = error
        payload = body.get_json()
        return jsonify({"valid": False, "message": payload["error"]}), code

    file_path = _safe_upload_path("validate")
    try:
        file.save(file_path)
        parsed_doc = pdf_parser.parse_annual_report(file_path)
        stats = _doc_stats(parsed_doc)
        msg = (
            f"PDF ready (vision mode, {stats['vision_pages']} scanned page(s))."
            if stats["extraction_mode"] == "vision"
            else f"{stats['financial_pages']} financial statement page(s) detected out of {stats['total_pages']}."
        )
        return jsonify({"valid": True, "message": msg, **stats}), 200
    except ValueError as e:
        return jsonify({"valid": False, "message": str(e)}), 200
    except Exception as e:
        logger.exception("Validation error")
        return jsonify({"valid": False, "message": f"Validation failed: {e}"}), 200
    finally:
        if os.path.exists(file_path):
            os.remove(file_path)


@app.route('/api/v1/analyze', methods=['POST'])
def analyze_report():
    """Full pipeline: parse → extract → ratios (current + prior) → flags → scores → narrative."""
    file, error = _uploaded_pdf()
    if error:
        return error

    company_name = (request.form.get('company_name') or 'Unknown Enterprise').strip()[:120]
    sector = (request.form.get('sector') or 'General Sector').strip()[:60]
    logger.info(f"Analysis requested for: {company_name} [{sector}]")

    file_path = _safe_upload_path("analyze")
    try:
        file.save(file_path)
        parsed_doc = pdf_parser.parse_annual_report(file_path)
        logger.info(
            f"PDF decoded. Pages: {parsed_doc.total_pages} | "
            f"Financial: {len(parsed_doc.financial_pages)} | Mode: {parsed_doc.extraction_mode}"
        )
        financials = extract_financials_with_retry(parsed_doc, company_name=company_name, sector=sector)
        return jsonify(build_analysis_payload(financials, _doc_stats(parsed_doc), company_name, sector)), 200

    except ValueError as e:
        logger.warning(f"Validation / parsing rejected: {e}")
        return jsonify({"error": str(e)}), 400
    except Exception as e:
        logger.exception("Unhandled pipeline exception")
        return jsonify({"error": f"Analysis failed: {e}"}), 500
    finally:
        if os.path.exists(file_path):
            os.remove(file_path)


@app.route('/api/v1/demo', methods=['GET'])
def demo_analysis():
    """Run the full analysis on a built-in fictional company: no PDF, no API key."""
    financials = demo_financials()
    stats = {
        "financial_pages": 6,
        "total_pages": 148,
        "context_chars": 0,
        "extraction_mode": "demo",
        "vision_pages": 0,
    }
    payload = build_analysis_payload(financials, stats, financials.company_name, financials.sector)
    payload["metadata"]["is_demo"] = True
    return jsonify(payload), 200



@app.route('/api/v1/report', methods=['POST'])
def generate_pdf_report():
    """Stream PDF from in-memory buffer using live ratios, flags, and narrative."""
    data = request.get_json() or {}
    company = data.get('company_name', 'Specified Corporate Entity').strip()
    sector = data.get('sector', 'General Sector').strip().upper()
    ratios_payload = data.get('ratios') or {}
    flags_payload = data.get('red_flags') or []
    narrative = data.get('narrative_reports') or {}
    executive = narrative.get('executive_summary') or data.get('summary', '')
    scores = data.get('scores') or {}

    try:
        logger.info(f"Generating analytics PDF for: {company}")
        buffer = io.BytesIO()

        doc = SimpleDocTemplate(
            buffer,
            pagesize=letter,
            rightMargin=36,
            leftMargin=36,
            topMargin=36,
            bottomMargin=36,
        )

        story = []
        styles = getSampleStyleSheet()

        title_style = ParagraphStyle(
            'DocTitle', parent=styles['Heading1'], fontName='Helvetica-Bold',
            fontSize=24, leading=28, textColor=colors.HexColor("#0f172a"), spaceAfter=4,
        )
        sub_title_style = ParagraphStyle(
            'DocSubtitle', parent=styles['Normal'], fontName='Helvetica-Bold',
            fontSize=10, leading=12, textColor=colors.HexColor("#0284c7"), spaceAfter=4,
        )
        meta_style = ParagraphStyle(
            'DocMeta', parent=styles['Normal'], fontName='Helvetica-Oblique',
            fontSize=9, textColor=colors.HexColor("#64748b"), spaceAfter=15,
        )
        section_heading = ParagraphStyle(
            'SectionHeading', parent=styles['Heading2'], fontName='Helvetica-Bold',
            fontSize=13, leading=16, textColor=colors.HexColor("#1e293b"),
            spaceBefore=16, spaceAfter=10, keepWithNext=True,
        )
        body_style = ParagraphStyle(
            'DocBody', parent=styles['Normal'], fontName='Helvetica',
            fontSize=10, leading=15, textColor=colors.HexColor("#334155"),
        )
        th_style = ParagraphStyle(
            'TableHeader', parent=styles['Normal'], fontName='Helvetica-Bold',
            fontSize=9, leading=11, textColor=colors.HexColor("#1e293b"),
        )

        def _fmt(val, is_pct=False):
            if val is None:
                return "N/A"
            return f"{val:.2f}%" if is_pct else f"{val:.2f}x"

        def _status_cell(key, val, is_pct=False):
            label = ratio_status_label(key, val)
            color = ratio_status_color(
                ratio_status_class(key, val) if val is not None else "N/A"
            )
            if label == "N/A":
                color = ratio_status_color("N/A")
            return Paragraph(f'<font color="{color}">{label}</font>', body_style)

        story.append(Paragraph(xml_escape(company.upper()), title_style))
        story.append(Paragraph(f"FINSIGHT BUSINESS ANALYTICS REPORT · {xml_escape(sector)} SECTOR", sub_title_style))
        story.append(Paragraph(
            f"Generated {date.today().isoformat()} · Multi-Period PSX Disclosure Analysis",
            meta_style,
        ))
        story.append(HRFlowable(width="100%", thickness=2, color=colors.HexColor("#0f172a"), spaceAfter=15))

        story.append(Paragraph("1. Executive Summary", section_heading))
        story.append(Paragraph(xml_escape(executive or "No executive summary available."), body_style))
        story.append(Spacer(1, 12))

        story.append(Paragraph("2. Performance Metrics Matrix", section_heading))

        metric_rows = [
            ('current_ratio', 'Current Liquidity Ratio', 'Liquidity', False),
            ('quick_ratio', 'Quick Ratio (Acid Test)', 'Liquidity', False),
            ('gross_margin', 'Gross Profit Margin', 'Profitability', True),
            ('net_margin', 'Net Profit Margin', 'Profitability', True),
            ('roe', 'Return on Equity (ROE)', 'Capital Efficiency', True),
            ('debt_to_equity', 'Debt-to-Equity', 'Leverage', False),
            ('interest_coverage', 'Interest Coverage', 'Debt Servicing', False),
            ('asset_turnover', 'Asset Turnover', 'Efficiency', False),
        ]

        ratio_data = [
            [
                Paragraph('<b>Metric</b>', th_style),
                Paragraph('<b>Category</b>', th_style),
                Paragraph('<b>Value</b>', th_style),
                Paragraph('<b>Status</b>', th_style),
            ],
        ]
        for key, label, category, is_pct in metric_rows:
            val = ratios_payload.get(key)
            ratio_data.append([
                Paragraph(label, body_style),
                Paragraph(category, body_style),
                Paragraph(_fmt(val, is_pct), body_style),
                _status_cell(key, val, is_pct),
            ])

        metric_table = Table(ratio_data, colWidths=[160, 130, 100, 110])
        metric_table.setStyle(TableStyle([
            ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor("#f8fafc")),
            ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
            ('BOTTOMPADDING', (0, 0), (-1, -1), 6),
            ('TOPPADDING', (0, 0), (-1, -1), 6),
            ('LINEBELOW', (0, 0), (-1, 0), 1.5, colors.HexColor("#94a3b8")),
            ('LINEBELOW', (0, 1), (-1, -1), 0.5, colors.HexColor("#e2e8f0")),
        ]))
        story.append(metric_table)
        story.append(Spacer(1, 14))

        health = scores.get('health') or {}
        zscore = scores.get('altman_z') or {}
        dp = scores.get('dupont') or {}
        if health.get('score') is not None or zscore.get('score') is not None or dp.get('roe') is not None:
            story.append(Paragraph("Composite Scores", section_heading))
            zone_text = {"safe": "Safe zone", "grey": "Grey zone", "distress": "Distress zone"}
            score_rows = [[Paragraph('<b>Signal</b>', th_style), Paragraph('<b>Value</b>', th_style),
                           Paragraph('<b>Reading</b>', th_style)]]
            if health.get('score') is not None:
                score_rows.append([Paragraph('Financial Health Score', body_style),
                                   Paragraph(f"{health['score']} / 100", body_style),
                                   Paragraph(f"Grade {health.get('grade', '-')}", body_style)])
            if zscore.get('score') is not None:
                score_rows.append([Paragraph("Altman Z''-Score (EM)", body_style),
                                   Paragraph(f"{zscore['score']:.2f}", body_style),
                                   Paragraph(zone_text.get(zscore.get('zone'), '-'), body_style)])
            if dp.get('roe') is not None:
                score_rows.append([Paragraph('DuPont ROE', body_style),
                                   Paragraph(f"{dp['net_margin']:.1f}% × {dp['asset_turnover']:.2f}x × "
                                             f"{dp['equity_multiplier']:.2f}x = {dp['roe']:.1f}%", body_style),
                                   Paragraph(f"Driven by {dp.get('driver') or '-'}", body_style)])
            score_table = Table(score_rows, colWidths=[160, 190, 150])
            score_table.setStyle(TableStyle([
                ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor("#f8fafc")),
                ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
                ('BOTTOMPADDING', (0, 0), (-1, -1), 6),
                ('TOPPADDING', (0, 0), (-1, -1), 6),
                ('LINEBELOW', (0, 0), (-1, 0), 1.5, colors.HexColor("#94a3b8")),
                ('LINEBELOW', (0, 1), (-1, -1), 0.5, colors.HexColor("#e2e8f0")),
            ]))
            story.append(score_table)
            story.append(Spacer(1, 14))

        story.append(Paragraph("3. Risk Exceptions & Diagnostic Index", section_heading))

        flag_data = [
            [
                Paragraph('<b>Severity</b>', th_style),
                Paragraph('<b>Category</b>', th_style),
                Paragraph('<b>Description</b>', th_style),
            ],
        ]

        if flags_payload:
            badge_colors = {"HIGH": "#b91c1c", "MEDIUM": "#b45309", "LOW": "#0284c7"}
            for f in flags_payload:
                pri = f.get('priority', 'LOW') if f.get('priority') in ('HIGH', 'MEDIUM', 'LOW') else 'LOW'
                flag_data.append([
                    Paragraph(f'<font color="{badge_colors.get(pri, "#64748b")}">[{pri}]</font>', body_style),
                    Paragraph(xml_escape(str(f.get('title', ''))), body_style),
                    Paragraph(xml_escape(str(f.get('description', ''))), body_style),
                ])
        else:
            flag_data.append([
                Paragraph('—', body_style),
                Paragraph('No anomalies', body_style),
                Paragraph('Rule-based threshold scan did not flag material risks.', body_style),
            ])

        flag_table = Table(flag_data, colWidths=[75, 140, 325])
        flag_table.setStyle(TableStyle([
            ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor("#f8fafc")),
            ('VALIGN', (0, 0), (-1, -1), 'TOP'),
            ('BOTTOMPADDING', (0, 0), (-1, -1), 8),
            ('TOPPADDING', (0, 0), (-1, -1), 8),
            ('LINEBELOW', (0, 0), (-1, 0), 1.5, colors.HexColor("#94a3b8")),
        ]))
        story.append(flag_table)

        if narrative.get('yoy_commentary'):
            story.append(Spacer(1, 12))
            story.append(Paragraph("4. Year-over-Year Trajectory", section_heading))
            story.append(Paragraph(xml_escape(narrative['yoy_commentary']), body_style))

        doc.build(story)
        buffer.seek(0)

        return send_file(
            buffer,
            as_attachment=True,
            download_name=f"{company.replace(' ', '_')}_Deep_Analysis_Report.pdf",
            mimetype='application/pdf',
        )

    except Exception as e:
        logger.error(f"Report generation error: {e}")
        return jsonify({"error": f"Failed to generate report: {str(e)}"}), 500


if __name__ == '__main__':
    port = int(os.environ.get("FINSIGHT_PORT", "5000"))
    debug = os.environ.get("FINSIGHT_DEBUG", "0") == "1"   # never on by default: the debugger allows code execution
    logger.info(f"Starting FinSight API on port {port} (debug={debug})")
    app.run(debug=debug, host=os.environ.get("FINSIGHT_HOST", "127.0.0.1"), port=port)
