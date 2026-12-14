import json
from datetime import date
from pathlib import Path

import pytest

from neotracker.fetch import FetchError, build_params, parse_cd, parse_response

FIXTURE = Path(__file__).parent / "fixtures" / "cad_sample_synthetic.json"


def load():
    return json.loads(FIXTURE.read_text())


def test_parse_fixture_row_count_and_types():
    rows = parse_response(load())
    assert len(rows) == 30
    r = rows[0]
    assert r["des"].startswith("SYN-")
    assert isinstance(r["dist_au"], float) and isinstance(r["v_rel_kms"], float)
    assert r["cd"][4] == "-" and "T" in r["cd"]  # ISO format


def test_blank_diameter_becomes_none():
    rows = parse_response(load())
    assert any(r["diameter_km"] is None for r in rows)
    assert any(r["diameter_km"] is not None for r in rows)


def test_empty_window_is_not_an_error():
    assert parse_response({"count": "0", "fields": ["des"], "signature": {}}) == []


def test_missing_fields_raises():
    with pytest.raises(FetchError):
        parse_response({"count": "1", "fields": ["des", "jd"], "data": [["x", "1"]]})


def test_malformed_payload_raises():
    with pytest.raises(FetchError):
        parse_response({"count": "1"})


def test_parse_cd_month_names():
    assert parse_cd("2026-Dec-20 12:34") == "2026-12-20T12:34:00"
    assert parse_cd("2027-Jan-05 00:01") == "2027-01-05T00:01:00"


class FakeResponse:
    def __init__(self, status, body=None):
        self.status_code, self._body, self.text = status, body, "err"

    def json(self):
        return self._body


class FakeSession:
    """Plays back a list of responses so the retry logic can be tested without a network."""

    def __init__(self, responses):
        self.responses, self.calls = list(responses), 0

    def get(self, url, params=None, timeout=None):
        self.calls += 1
        return self.responses.pop(0)


def test_fetch_retries_server_errors_then_succeeds(monkeypatch):
    from neotracker import fetch

    monkeypatch.setattr(fetch.time, "sleep", lambda s: None)
    session = FakeSession([FakeResponse(503), FakeResponse(200, {"count": "0"})])
    assert fetch.fetch_raw({}, session=session) == {"count": "0"}
    assert session.calls == 2


def test_fetch_does_not_retry_client_errors(monkeypatch):
    from neotracker import fetch

    monkeypatch.setattr(fetch.time, "sleep", lambda s: None)
    session = FakeSession([FakeResponse(400)])
    with pytest.raises(FetchError):
        fetch.fetch_raw({}, session=session)
    assert session.calls == 1


def test_fetch_gives_up_after_retries(monkeypatch):
    from neotracker import fetch

    monkeypatch.setattr(fetch.time, "sleep", lambda s: None)
    session = FakeSession([FakeResponse(500)] * 3)
    with pytest.raises(FetchError):
        fetch.fetch_raw({}, retries=3, session=session)
    assert session.calls == 3


def test_build_params_and_validation():
    p = build_params(date(2026, 12, 14), date(2027, 2, 12), 0.05, pha_only=True)
    assert p["date-min"] == "2026-12-14" and p["dist-max"] == "0.05" and p["pha"] == "true"
    with pytest.raises(ValueError):
        build_params(date(2027, 1, 2), date(2027, 1, 1))
    with pytest.raises(ValueError):
        build_params(date(2027, 1, 1), date(2027, 1, 2), dist_max_au=0)
