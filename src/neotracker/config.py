"""Constants and paths. Every assumption lives here so it is easy to find and defend."""

from __future__ import annotations

import os
from pathlib import Path

# --- Unit conversions -------------------------------------------------------
AU_KM = 149_597_870.7  # 1 astronomical unit in km (IAU definition)
LD_KM = 384_400.0  # 1 lunar distance in km (mean Earth-Moon distance)
AU_TO_LD = AU_KM / LD_KM  # about 389.17 lunar distances per au

# --- Diameter estimate ------------------------------------------------------
# Albedo is the fraction of sunlight an asteroid reflects. It is usually unknown,
# so we use a commonly used default and show a low/high range as honest uncertainty.
DEFAULT_ALBEDO = 0.14
ALBEDO_BRIGHT = 0.25  # reflective surface -> smaller body for the same brightness
ALBEDO_DARK = 0.05  # dark surface -> larger body for the same brightness

# --- Data source ------------------------------------------------------------
CAD_URL = "https://ssd-api.jpl.nasa.gov/cad.api"  # JPL SBDB Close-Approach Data API

# --- Paths ------------------------------------------------------------------
ROOT = Path(__file__).resolve().parents[2]
DATA_DIR = Path(os.environ.get("NEO_DATA_DIR", ROOT / "data"))
RAW_DIR = DATA_DIR / "raw"
DB_PATH = DATA_DIR / "neo.sqlite"
