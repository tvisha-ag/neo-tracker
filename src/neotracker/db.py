"""SQLite storage. One table, one row per (object, approach time).

SQLite needs no server: the whole database is the single file data/neo.sqlite.
Re-running an ingest updates existing rows instead of duplicating them (an "upsert"),
because the primary key is (des, jd).
"""

from __future__ import annotations

import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from typing import Iterable, Optional

import pandas as pd

from .config import DB_PATH

SCHEMA = """
CREATE TABLE IF NOT EXISTS close_approaches (
    des               TEXT NOT NULL,   -- designation, e.g. '2020 AB'
    jd                REAL NOT NULL,   -- Julian date of closest approach
    cd                TEXT NOT NULL,   -- calendar date, ISO format
    orbit_id          TEXT,
    dist_au           REAL,            -- nominal miss distance
    dist_min_au       REAL,            -- 3-sigma minimum (worst case)
    dist_max_au       REAL,            -- 3-sigma maximum
    v_rel_kms         REAL,            -- speed relative to Earth
    v_inf_kms         REAL,
    h_mag             REAL,            -- absolute magnitude (brightness proxy for size)
    diameter_km       REAL,            -- only when JPL provides one
    diameter_sigma_km REAL,
    fullname          TEXT,
    fetched_at        TEXT NOT NULL,   -- when we downloaded this row (UTC)
    PRIMARY KEY (des, jd)
);
"""

COLUMNS = [
    "des", "jd", "cd", "orbit_id", "dist_au", "dist_min_au", "dist_max_au",
    "v_rel_kms", "v_inf_kms", "h_mag", "diameter_km", "diameter_sigma_km",
    "fullname", "fetched_at",
]


def connect(path: Optional[Path] = None) -> sqlite3.Connection:
    """Open (and create if needed) the database."""
    path = Path(path) if path else DB_PATH
    path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(path)
    conn.executescript(SCHEMA)
    return conn


def upsert_rows(conn: sqlite3.Connection, rows: Iterable[dict], fetched_at: Optional[str] = None) -> int:
    """Insert rows, replacing any with the same (des, jd). Returns how many were written."""
    stamp = fetched_at or datetime.now(timezone.utc).isoformat(timespec="seconds")
    payload = [tuple({**r, "fetched_at": stamp}[c] for c in COLUMNS) for r in rows]
    placeholders = ",".join("?" * len(COLUMNS))
    with conn:  # one transaction: all rows land or none do
        conn.executemany(
            f"INSERT OR REPLACE INTO close_approaches ({','.join(COLUMNS)}) VALUES ({placeholders})",
            payload,
        )
    return len(payload)


def load_df(conn: sqlite3.Connection) -> pd.DataFrame:
    """Load everything, soonest approach first, with a real datetime column."""
    df = pd.read_sql_query("SELECT * FROM close_approaches ORDER BY jd", conn)
    if not df.empty:
        df["cd"] = pd.to_datetime(df["cd"])
    return df
