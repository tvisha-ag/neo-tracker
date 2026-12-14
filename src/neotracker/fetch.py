"""Download and parse close-approach data from the JPL Close-Approach Data (CAD) API.

The API returns JSON shaped like this (every value is a string):

    {"signature": {...}, "count": "2",
     "fields": ["des", "orbit_id", "jd", "cd", "dist", "dist_min", "dist_max",
                "v_rel", "v_inf", "t_sigma_f", "h", ...],
     "data": [["2020 AB", "12", "2461000.5", "2026-Dec-20 12:34", "0.01", ...], ...]}

`fields` names the columns and `data` holds one list per close approach, so we zip
them together. Docs: https://ssd-api.jpl.nasa.gov/doc/cad.html
"""

from __future__ import annotations

import time
from datetime import date
from typing import Any, Optional

import requests

from .config import CAD_URL

_MONTHS = {
    m: i
    for i, m in enumerate(
        ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"],
        start=1,
    )
}
REQUIRED_FIELDS = {"des", "jd", "cd", "dist", "dist_min", "dist_max", "v_rel"}


class FetchError(RuntimeError):
    """Raised when the API cannot be reached or returns something unexpected."""


def build_params(
    date_min: date,
    date_max: date,
    dist_max_au: float = 0.05,
    pha_only: bool = False,
) -> dict[str, str]:
    """Build the query string. Explicit dates (not '+60') keep every run reproducible."""
    if date_max < date_min:
        raise ValueError("date_max must not be before date_min")
    if dist_max_au <= 0:
        raise ValueError("dist_max_au must be positive")
    return {
        "date-min": date_min.isoformat(),
        "date-max": date_max.isoformat(),
        "dist-max": f"{dist_max_au:g}",  # astronomical units by default
        "neo": "true",
        "pha": "true" if pha_only else "false",
        "diameter": "true",  # ask for the diameter estimate when JPL has one
        "fullname": "true",
    }


def fetch_raw(
    params: dict[str, str],
    retries: int = 3,
    timeout: float = 30.0,
    session: Optional[requests.Session] = None,
) -> dict[str, Any]:
    """GET the API with simple retries. Client errors (4xx) are not retried."""
    http = session or requests
    last_error: Optional[Exception] = None
    for attempt in range(1, retries + 1):
        try:
            resp = http.get(CAD_URL, params=params, timeout=timeout)
        except requests.RequestException as exc:  # network problem: wait and retry
            last_error = exc
        else:
            if resp.status_code == 200:
                try:
                    return resp.json()
                except ValueError as exc:
                    raise FetchError("API returned a non-JSON body") from exc
            if 400 <= resp.status_code < 500:
                raise FetchError(f"API rejected the request ({resp.status_code}): {resp.text[:200]}")
            last_error = FetchError(f"server error {resp.status_code}")
        if attempt < retries:
            time.sleep(2**attempt)  # 2s, 4s, ...
    raise FetchError(f"giving up after {retries} attempts: {last_error}")


def _num(value: Any) -> Optional[float]:
    """Convert API strings to float; blank or missing becomes None."""
    if value is None or value == "":
        return None
    return float(value)


def parse_cd(cd: str) -> str:
    """'2026-Dec-20 12:34' -> '2026-12-20T12:34:00'. Month names are mapped by hand so
    parsing does not depend on the computer's language settings."""
    day_part, _, time_part = cd.strip().partition(" ")
    year, mon, day = day_part.split("-")
    hh, mm, *rest = (time_part or "00:00").split(":")
    ss = rest[0] if rest else "00"
    return f"{int(year):04d}-{_MONTHS[mon]:02d}-{int(day):02d}T{int(hh):02d}:{int(mm):02d}:{int(float(ss)):02d}"


def parse_response(payload: dict[str, Any]) -> list[dict[str, Any]]:
    """Turn the raw API payload into a list of clean dictionaries with unit-suffixed names."""
    fields = payload.get("fields")
    data = payload.get("data")
    if int(payload.get("count", 0) or 0) == 0 and not data:
        return []  # a quiet window is valid, not an error
    if not fields or data is None:
        raise FetchError("unexpected response shape: missing 'fields' or 'data'")
    index = {name: i for i, name in enumerate(fields)}
    missing = REQUIRED_FIELDS - set(index)
    if missing:
        raise FetchError(f"response is missing fields: {sorted(missing)}")

    def get(row: list[Any], name: str) -> Any:
        return row[index[name]] if name in index else None

    rows = []
    for row in data:
        fullname = get(row, "fullname")
        rows.append(
            {
                "des": str(get(row, "des")).strip(),
                "orbit_id": get(row, "orbit_id"),
                "jd": _num(get(row, "jd")),
                "cd": parse_cd(get(row, "cd")),
                "dist_au": _num(get(row, "dist")),
                "dist_min_au": _num(get(row, "dist_min")),
                "dist_max_au": _num(get(row, "dist_max")),
                "v_rel_kms": _num(get(row, "v_rel")),
                "v_inf_kms": _num(get(row, "v_inf")),
                "h_mag": _num(get(row, "h")),
                "diameter_km": _num(get(row, "diameter")),
                "diameter_sigma_km": _num(get(row, "diameter_sigma")),
                "fullname": fullname.strip() if isinstance(fullname, str) else None,
            }
        )
    return rows
