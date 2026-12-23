import io
import os
from types import SimpleNamespace

import app as app_module

MINIMAL_PDF = b"%PDF-1.4\n%fake but starts with the magic bytes\n"


def test_health(client):
    res = client.get("/api/v1/health")
    assert res.status_code == 200
    assert res.get_json()["status"] == "healthy"


def test_demo_endpoint_returns_full_payload(client):
    data = client.get("/api/v1/demo").get_json()
    assert data["metadata"]["is_demo"] is True
    assert data["ratios"]["current_ratio"] < 1
    assert data["scores"]["health"]["score"] is not None
    assert data["scores"]["altman_z"]["zone"] in {"safe", "grey", "distress"}
    assert data["scores"]["dupont"]["roe"] is not None
    assert data["financials"]["prior"]["reporting_period"] == "FY2024"
    assert data["risk_profile"]["high_severity_count"] >= 1


def test_analyze_rejects_non_pdf(client):
    res = client.post("/api/v1/analyze", data={"file": (io.BytesIO(b"hello"), "notes.txt")},
                      content_type="multipart/form-data")
    assert res.status_code == 400


def test_analyze_rejects_renamed_non_pdf(client):
    res = client.post("/api/v1/analyze", data={"file": (io.BytesIO(b"MZ\x90\x00 exe"), "report.pdf")},
                      content_type="multipart/form-data")
    assert res.status_code == 400


def test_upload_name_cannot_escape_upload_dir(client, tmp_path, monkeypatch, demo):
    """A malicious filename must not decide where the upload is written."""
    saved = []

    def fake_parse(path):
        saved.append(path)
        return SimpleNamespace(financial_pages=[1], total_pages=1, full_text="x",
                               extraction_mode="text", visual_pages=[])

    monkeypatch.setattr(app_module.pdf_parser, "parse_annual_report", fake_parse)
    monkeypatch.setattr(app_module, "extract_financials_with_retry", lambda *a, **k: demo)

    res = client.post("/api/v1/analyze",
                      data={"file": (io.BytesIO(MINIMAL_PDF), "../../evil.pdf"), "company_name": "Test"},
                      content_type="multipart/form-data")
    assert res.status_code == 200
    assert os.path.dirname(saved[0]) == str(tmp_path)
    assert "evil" not in os.path.basename(saved[0])
    assert not os.path.exists(saved[0])          # temp file cleaned up


def test_report_pdf_is_generated(client):
    demo = client.get("/api/v1/demo").get_json()
    res = client.post("/api/v1/report", json={
        "company_name": "<script>Acme & Sons</script>",
        "sector": demo["metadata"]["sector"],
        "ratios": demo["ratios"],
        "red_flags": demo["red_flags"],
        "narrative_reports": demo["narrative_reports"],
        "scores": demo["scores"],
    })
    assert res.status_code == 200
    assert res.data[:5] == b"%PDF-"
