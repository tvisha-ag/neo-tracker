import json
from pathlib import Path

from neotracker import db, ingest
from neotracker.fetch import parse_response

FIXTURE = Path(__file__).parent / "fixtures" / "cad_sample_synthetic.json"


def rows():
    return parse_response(json.loads(FIXTURE.read_text()))


def test_upsert_is_idempotent(tmp_path):
    conn = db.connect(tmp_path / "t.sqlite")
    db.upsert_rows(conn, rows())
    db.upsert_rows(conn, rows())  # same data again must not duplicate
    assert len(db.load_df(conn)) == 30


def test_upsert_updates_existing_row(tmp_path):
    conn = db.connect(tmp_path / "t.sqlite")
    data = rows()
    db.upsert_rows(conn, data)
    data[0]["dist_au"] = 0.123
    db.upsert_rows(conn, data)
    df = db.load_df(conn)
    assert len(df) == 30
    assert (df["dist_au"] == 0.123).sum() == 1


def test_load_df_sorted_and_typed(tmp_path):
    conn = db.connect(tmp_path / "t.sqlite")
    db.upsert_rows(conn, rows())
    df = db.load_df(conn)
    assert df["jd"].is_monotonic_increasing
    assert str(df["cd"].dtype).startswith("datetime64")


def test_empty_database_loads_empty(tmp_path):
    conn = db.connect(tmp_path / "empty.sqlite")
    assert db.load_df(conn).empty


def test_cli_ingest_from_file(tmp_path, capsys):
    target = tmp_path / "cli.sqlite"
    code = ingest.main(["--from-file", str(FIXTURE), "--db", str(target)])
    assert code == 0
    assert "wrote 30 rows" in capsys.readouterr().out
    assert len(db.load_df(db.connect(target))) == 30
