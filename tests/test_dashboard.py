"""Smoke test: the dashboard must run end to end on demo data without raising."""

import importlib
from pathlib import Path

import pytest

pytest.importorskip("streamlit")
from streamlit.testing.v1 import AppTest  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
FIXTURE = ROOT / "tests" / "fixtures" / "cad_sample_synthetic.json"


def _run(monkeypatch, tmp_path, load_data):
    monkeypatch.setenv("NEO_DATA_DIR", str(tmp_path))
    import neotracker.config as config

    importlib.reload(config)
    import neotracker.db as db

    importlib.reload(db)
    if load_data:
        from neotracker import ingest

        ingest.main(["--from-file", str(FIXTURE)])
    at = AppTest.from_file(str(ROOT / "app" / "dashboard.py"), default_timeout=30)
    at.run()
    return at


def test_dashboard_renders_with_data(monkeypatch, tmp_path):
    at = _run(monkeypatch, tmp_path, load_data=True)
    assert not at.exception
    assert any("SYNTHETIC" in w.value for w in at.warning)
    assert len(at.metric) == 3


def test_dashboard_handles_empty_database(monkeypatch, tmp_path):
    at = _run(monkeypatch, tmp_path, load_data=False)
    assert not at.exception
    assert any("No data yet" in i.value for i in at.info)
