# FinSight — AI analysis of PSX annual reports

FinSight reads a Pakistan Stock Exchange annual report (PDF), extracts the financial statements with an LLM, and turns them into an analyst-style dashboard: 17 ratios, a 0–100 health score, an Altman Z″ bankruptcy-risk score, a DuPont breakdown of ROE, rule-based red flags, year-over-year comparison and a downloadable PDF report.

![FinSight dashboard on the built-in demo company](docs/dashboard.png)

**Try it without a PDF or an API key:** start both servers and open <http://localhost:3000/results?demo=1>. The demo company, *Ravi Valley Cement*, is fictional and its figures are illustrative.

---

## What it does

| Stage | How |
|---|---|
| **1. PDF parsing** | PyMuPDF + pdfplumber. Pages are scored by keyword density so only financial-statement pages reach the LLM. Scanned reports fall back to page images (vision mode). |
| **2. Extraction** | Google Gemini 2.5 Flash with a Pydantic response schema, temperature 0, and exponential backoff on rate limits. Current and prior year are extracted together. |
| **3. Ratios** | Liquidity, profitability, leverage, efficiency and cash-flow ratios. Every division is guarded: missing data gives *unknown*, never a crash and never a misleading zero. |
| **4. Scores** | **Health score** (category averages of Healthy / Marginal / Concern checks, minus a penalty for high-severity flags), **Altman Z″-score** (emerging-markets variant, safe / grey / distress zones) and **DuPont** (margin × turnover × leverage = ROE, with the dominant driver named). |
| **5. Red flags** | Threshold rules plus YoY checks (revenue contraction, profit turning to loss), sorted by severity. |
| **6. Narrative & report** | Section-by-section analyst commentary and a ReportLab PDF with the metrics matrix, composite scores and risk index. |

## Tech stack

- **Backend:** Python 3.10+, Flask, Pydantic v2, PyMuPDF, pdfplumber, Google Gemini (`google-genai`), ReportLab
- **Frontend:** Next.js 14 (App Router), TypeScript, Recharts, Lucide icons
- **Quality:** pytest suite (engines + API), GitHub Actions CI (tests, type-check, production build)

## Quick start

```bash
# Backend
pip install -r requirements.txt
export GEMINI_API_KEY=your-key          # free key: https://aistudio.google.com/apikey (not needed for the demo)
cd finsight && python app.py            # http://127.0.0.1:5000

# Frontend (second terminal)
cd finsight-frontend
npm install
npm run dev                             # http://localhost:3000
```

All settings are environment variables; see [.env.example](.env.example).

### Command line

```bash
python finsight/pipeline.py analyse --pdf reports/275666.pdf --company "Company Name" --sector cement --output results/
python finsight/pipeline.py validate --ground-truth ground_truth/ --extractions results/ --tolerance 2.0
```

## API

| Method | Route | Purpose |
|---|---|---|
| `GET` | `/api/v1/health` | Liveness, and whether an LLM key is configured |
| `POST` | `/api/v1/validate` | Pre-flight check of a PDF: page count, financial pages found, text or vision mode |
| `POST` | `/api/v1/analyze` | Full pipeline. Multipart: `file`, `company_name`, `sector` |
| `GET` | `/api/v1/demo` | Same response shape, computed on the built-in fictional company |
| `POST` | `/api/v1/report` | Builds the PDF report from an analysis payload |

## Security and robustness

- Uploads are saved under a server-generated name in a temp folder; the client's filename never touches the filesystem (no path traversal).
- Files must start with the `%PDF-` magic bytes; size is capped (`FINSIGHT_MAX_UPLOAD_MB`, default 40).
- CORS is limited to configured origins, and the Flask debugger is off unless `FINSIGHT_DEBUG=1`.
- User text is escaped before it enters the PDF report markup.

## Tests

```bash
pip install -r requirements-dev.txt
python -m pytest finsight/tests
```

The suite checks the ratio maths against hand-computed values, the Z″ formula, DuPont reconciliation, red-flag rules, LLM output coercion (`"(1,200)"` → `-1200`), and the API: demo payload, PDF generation, non-PDF and disguised uploads, and that a malicious filename cannot choose where a file is written. The LLM is never called in tests.

## Project structure

```
finsight/
├── app.py                 Flask API (analyze, validate, demo, report)
├── pipeline.py            CLI: analyse a PDF, validate extraction accuracy
├── core/
│   ├── pdf_parser.py      page classification, tables, vision fallback
│   ├── llm_extractor.py   Gemini structured extraction + retry
│   ├── ratio_engine.py    17 guarded ratios
│   ├── scoring.py         health score, Altman Z″, DuPont
│   ├── red_flag_engine.py threshold + YoY rules
│   ├── summary_generator.py
│   └── sample_data.py     fictional demo company
├── models/financial_schema.py   Pydantic contract shared by every layer
├── utils/                 thresholds, ground-truth validator
└── tests/
finsight-frontend/
├── app/upload             upload, validation, demo entry
├── app/results            dashboard
└── components/results     score strip, ratio table, flags, charts, commentary
```

## Validating extraction accuracy

Each file in `ground_truth/` maps dotted field paths to hand-checked figures:

```json
{
  "company": "Company Name",
  "period": "FY2024",
  "figures": {
    "current_period.income_statement.revenue": 85234000,
    "current_period.balance_sheet.total_assets": 220000000
  }
}
```

`pipeline.py validate` compares extractions within a tolerance (default 2%) and writes a per-field CSV.

## Design decisions

- **One schema, every layer.** `financial_schema.py` is the contract between the parser, the LLM, the engines and the API.
- **Unknown is not zero.** If no debt line was extracted, leverage is reported as unknown instead of "debt-free".
- **Context budgeting.** Only classified financial pages are sent to the LLM, which cuts tokens and improves accuracy.
- **Self-reported confidence.** The model rates its own extraction, and inconsistencies (e.g. gross profit ≠ revenue − COGS) are surfaced in the notes.

> FinSight is an analysis aid, not investment advice. Always confirm figures against the audited statements.
