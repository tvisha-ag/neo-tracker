"""Command-line entry point: download (or load from a file) and store close approaches.

    python -m neotracker.ingest --days 60
    python -m neotracker.ingest --from-file tests/fixtures/cad_sample_synthetic.json
"""

from __future__ import annotations

import argparse
import json
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Optional

from . import db
from .config import RAW_DIR
from .fetch import build_params, fetch_raw, parse_response


def main(argv: Optional[list[str]] = None) -> int:
    ap = argparse.ArgumentParser(description="Ingest NEO close-approach data into SQLite.")
    ap.add_argument("--days", type=int, default=60, help="how many days ahead to fetch (default 60)")
    ap.add_argument("--dist-max-au", type=float, default=0.05, help="max miss distance in au (default 0.05)")
    ap.add_argument("--pha-only", action="store_true", help="only potentially hazardous asteroids")
    ap.add_argument("--from-file", type=Path, help="load a saved API JSON file instead of downloading")
    ap.add_argument("--db", type=Path, help="database path (default data/neo.sqlite)")
    args = ap.parse_args(argv)

    if args.from_file:
        payload = json.loads(args.from_file.read_text())
        source = f"file {args.from_file}"
    else:
        today = date.today()
        params = build_params(today, today + timedelta(days=args.days), args.dist_max_au, args.pha_only)
        payload = fetch_raw(params)
        # Keep the untouched response so any result can be reproduced later.
        RAW_DIR.mkdir(parents=True, exist_ok=True)
        stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
        (RAW_DIR / f"cad_{stamp}.json").write_text(json.dumps(payload))
        source = "JPL CAD API"

    rows = parse_response(payload)
    conn = db.connect(args.db)
    written = db.upsert_rows(conn, rows)
    print(f"Source: {source}. Parsed {len(rows)} close approaches, wrote {written} rows.")
    if rows:
        nearest = min(rows, key=lambda r: r["dist_au"])
        print(f"Nearest in this batch: {nearest['des']} at {nearest['dist_au']:.5f} au on {nearest['cd']}.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
