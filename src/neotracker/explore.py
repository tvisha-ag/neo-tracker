"""Exploration charts and summary statistics for the stored close approaches.

    python -m neotracker.explore

Writes 5 PNG charts and summary.txt into docs/figures/ (use --out to change). Run it after an
ingest; the figures go straight into your README and report.
"""

from __future__ import annotations

import argparse
from pathlib import Path
from typing import Optional

import matplotlib

matplotlib.use("Agg")  # draw straight to files; no window needed
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

from . import db, risk  # noqa: E402
from .config import ROOT  # noqa: E402

BAND_COLORS = {"low": "#4c78a8", "medium": "#f58518", "high": "#e45756"}
COMPONENT_COLORS = {"Proximity": "#4c78a8", "Size": "#f58518", "Speed": "#54a24b"}


def _save(fig, path: Path) -> Path:
    fig.tight_layout()
    fig.savefig(path, dpi=150)
    plt.close(fig)
    return path


def chart_h_histogram(df: pd.DataFrame, out: Path) -> Path:
    """How bright (so roughly how big) are the objects? Higher H means smaller."""
    fig, ax = plt.subplots(figsize=(7, 4))
    ax.hist(df["h_mag"].dropna(), bins=12, color="#4c78a8", edgecolor="white")
    ax.set_xlabel("Absolute magnitude H (higher = smaller object)")
    ax.set_ylabel("Number of close approaches")
    ax.set_title("Size distribution of close approaches")
    return _save(fig, out / "1_h_histogram.png")


def chart_distance_vs_speed(df: pd.DataFrame, out: Path) -> Path:
    """Which approaches are both close and fast? Dot size follows estimated diameter."""
    fig, ax = plt.subplots(figsize=(7, 4.5))
    sizes = 20 + 8 * np.sqrt(df["diameter_m"].fillna(10).clip(lower=0))
    for band, color in BAND_COLORS.items():
        sel = df["risk_band"] == band
        ax.scatter(df.loc[sel, "dist_min_ld"], df.loc[sel, "v_rel_kms"], s=sizes[sel],
                   c=color, alpha=0.75, edgecolor="white", label=band)
    ax.set_xlabel("Worst-case miss distance (lunar distances)")
    ax.set_ylabel("Relative speed (km/s)")
    ax.set_title("Distance versus speed (dot size = estimated diameter)")
    ax.legend(title="Risk band")
    return _save(fig, out / "2_distance_vs_speed.png")


def chart_weekly_counts(df: pd.DataFrame, out: Path) -> Path:
    """How many approaches per week? The first and last weeks may be partial."""
    weeks = df["cd"].dt.to_period("W").dt.start_time
    counts = weeks.value_counts().sort_index()
    fig, ax = plt.subplots(figsize=(8, 4))
    ax.bar(range(len(counts)), counts.values, color="#4c78a8")
    ax.set_xticks(range(len(counts)))
    ax.set_xticklabels([d.strftime("%d %b") for d in counts.index], rotation=45, ha="right")
    ax.set_xlabel("Week starting (first and last weeks may be partial)")
    ax.set_ylabel("Close approaches")
    ax.set_title("Close approaches per week")
    return _save(fig, out / "3_weekly_counts.png")


def chart_top_diameters(df: pd.DataFrame, out: Path, n: int = 10) -> Path:
    """Top objects by score, with the size uncertainty from unknown albedo (0.05 to 0.25)."""
    top = df.dropna(subset=["risk_score", "diameter_m"]).nlargest(n, "risk_score").iloc[::-1]
    fig, ax = plt.subplots(figsize=(7.5, 4.5))
    ypos = np.arange(len(top))
    lower = np.clip(top["diameter_m"] - top["diameter_low_m"], 0, None)
    upper = np.clip(top["diameter_high_m"] - top["diameter_m"], 0, None)
    ax.errorbar(top["diameter_m"], ypos, xerr=[lower, upper], fmt="o", color="#e45756",
                ecolor="#999999", capsize=3)
    ax.set_yticks(ypos)
    ax.set_yticklabels(top["des"])
    ax.set_xscale("log")
    ax.set_xlabel("Estimated diameter in metres (log scale; bars = albedo 0.25 to 0.05)")
    ax.set_title(f"Top {len(top)} by score: how uncertain is the size?")
    return _save(fig, out / "4_top_diameter_ranges.png")


def chart_score_components(df: pd.DataFrame, out: Path, n: int = 10) -> Path:
    """What is driving each high score: proximity, size or speed?"""
    top = df.dropna(subset=["risk_score"]).nlargest(n, "risk_score").iloc[::-1]
    parts = {
        "Proximity": 100 * risk.W_PROXIMITY * top["proximity_score"],
        "Size": 100 * risk.W_SIZE * top["size_score"],
        "Speed": 100 * risk.W_SPEED * top["speed_score"],
    }
    fig, ax = plt.subplots(figsize=(7.5, 4.5))
    left = np.zeros(len(top))
    for name, values in parts.items():
        ax.barh(top["des"], values, left=left, color=COMPONENT_COLORS[name], label=name)
        left += values.to_numpy()
    ax.set_xlabel("Score points (maximum 100)")
    ax.set_title(f"What drives the top {len(top)} scores")
    ax.legend(loc="lower right")
    return _save(fig, out / "5_score_components.png")


def summary(df: pd.DataFrame) -> str:
    """Plain-text facts to quote in the README and report."""
    scored = df.dropna(subset=["risk_score"])
    closest = df.loc[df["dist_min_ld"].idxmin()]
    fastest = df.loc[df["v_rel_kms"].idxmax()]
    biggest = df.loc[df["diameter_m"].idxmax()] if df["diameter_m"].notna().any() else None
    bands = df["risk_band"].value_counts().reindex(["low", "medium", "high"]).fillna(0).astype(int)
    lines = [
        f"Close approaches: {len(df)} ({df['des'].nunique()} distinct objects)",
        f"Date range: {df['cd'].min():%Y-%m-%d} to {df['cd'].max():%Y-%m-%d}",
        f"Rows with a JPL-supplied diameter: {df['diameter_km'].notna().mean() * 100:.0f}%",
        f"Median H: {df['h_mag'].median():.1f}",
        f"Median estimated diameter: {df['diameter_m'].median():.0f} m",
        f"Closest worst-case pass: {closest['des']} at {closest['dist_min_ld']:.2f} LD on {closest['cd']:%Y-%m-%d}",
        f"Fastest: {fastest['des']} at {fastest['v_rel_kms']:.1f} km/s",
    ]
    if biggest is not None:
        lines.append(f"Largest estimated: {biggest['des']} at {biggest['diameter_m']:.0f} m")
    lines.append(f"Risk bands: low {bands['low']}, medium {bands['medium']}, high {bands['high']}")
    lines.append(f"Score: median {scored['risk_score'].median():.0f}, maximum {scored['risk_score'].max():.0f}")
    return "\n".join(lines)


def main(argv: Optional[list[str]] = None) -> int:
    ap = argparse.ArgumentParser(description="Make exploration charts from the NEO database.")
    ap.add_argument("--db", type=Path, help="database path (default data/neo.sqlite)")
    ap.add_argument("--out", type=Path, default=ROOT / "docs" / "figures", help="output folder")
    args = ap.parse_args(argv)

    df = db.load_df(db.connect(args.db))
    if df.empty:
        print("No data in the database. Run: python -m neotracker.ingest --days 60")
        return 1
    df = risk.add_risk(df)
    args.out.mkdir(parents=True, exist_ok=True)

    written = [
        chart_h_histogram(df, args.out),
        chart_distance_vs_speed(df, args.out),
        chart_weekly_counts(df, args.out),
        chart_top_diameters(df, args.out),
        chart_score_components(df, args.out),
    ]
    text = summary(df)
    (args.out / "summary.txt").write_text(text + "\n")
    print(text)
    print(f"\nSaved {len(written)} charts and summary.txt in {args.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
