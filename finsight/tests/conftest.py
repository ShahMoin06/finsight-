import sys
from pathlib import Path

import pytest

# The package modules import each other as top-level names (core.*, models.*).
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from core.sample_data import demo_financials  # noqa: E402


@pytest.fixture
def demo():
    return demo_financials()


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setenv("FINSIGHT_UPLOAD_DIR", str(tmp_path))
    import app as app_module
    monkeypatch.setattr(app_module, "UPLOAD_FOLDER", str(tmp_path))
    app_module.app.config["TESTING"] = True
    with app_module.app.test_client() as c:
        yield c
