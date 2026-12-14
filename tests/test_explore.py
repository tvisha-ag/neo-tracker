import json
from pathlib import Path

import pytest

pytest.importorskip("matplotlib")

from neotracker import db, explore  # noqa: E402
from neotracker.fetch import parse_response  # noqa: E402

FIXTURE = Path(__file__).parent / "fixtures" / "cad_sample_synthetic.json"


def test_explore_writes_five_charts_and_summary(tmp_path):
    database = tmp_path / "t.sqlite"
    db.upsert_rows(db.connect(database), parse_response(json.loads(FIXTURE.read_text())))
    out = tmp_path / "figs"
    assert explore.main(["--db", str(database), "--out", str(out)]) == 0
    assert len(list(out.glob("*.png"))) == 5
    assert "Close approaches: 30" in (out / "summary.txt").read_text()


def test_explore_works_when_jpl_gives_no_diameters(tmp_path):
    # Real regression: live data had 0% JPL diameters, which broke the charts.
    rows = parse_response(json.loads(FIXTURE.read_text()))
    for r in rows:
        r["diameter_km"] = None
        r["diameter_sigma_km"] = None
    database = tmp_path / "nodiam.sqlite"
    db.upsert_rows(db.connect(database), rows)
    out = tmp_path / "figs"
    assert explore.main(["--db", str(database), "--out", str(out)]) == 0
    assert len(list(out.glob("*.png"))) == 5
    assert "JPL-supplied diameter: 0%" in (out / "summary.txt").read_text()


def test_explore_handles_empty_database(tmp_path, capsys):
    code = explore.main(["--db", str(tmp_path / "empty.sqlite"), "--out", str(tmp_path / "figs")])
    assert code == 1
    assert "No data" in capsys.readouterr().out
