"""Explainable risk score for close approaches.

IMPORTANT: this is a transparent teaching heuristic, NOT an official hazard rating.
NASA's impact monitoring uses the Torino and Palermo scales, which need impact
probabilities. A close approach with a small miss distance is not an impact. Version 1.1
of this project compares this score against the published Palermo-scale work (Chesley
et al., 2002) so the weights below can be justified or changed with evidence.

The score has three parts, each scaled to 0..1 so they can be added fairly:
  proximity  how close the WORST-CASE (3-sigma minimum) pass is
  size       estimated diameter, on a log scale (a 1 km body is far worse than 10 m)
  speed      relative velocity (impact energy grows with the square of speed)
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from .config import ALBEDO_BRIGHT, ALBEDO_DARK, AU_TO_LD, DEFAULT_ALBEDO

# Weights are assumptions. They sum to 1 so the final score runs 0..100.
W_PROXIMITY, W_SIZE, W_SPEED = 0.4, 0.4, 0.2

# Thresholds for the three labels shown on the dashboard.
BAND_MEDIUM, BAND_HIGH = 25.0, 50.0


def diameter_km_from_h(h_mag, albedo: float = DEFAULT_ALBEDO):
    """Estimate diameter (km) from absolute magnitude H and geometric albedo p:

        D = 1329 / sqrt(p) * 10 ** (-H / 5)

    Brighter (lower H) or more reflective means a different size for the same light, which
    is why albedo uncertainty gives a range, not one number.
    """
    h = np.asarray(h_mag, dtype=float)
    return 1329.0 / np.sqrt(albedo) * 10.0 ** (-h / 5.0)


def proximity_score(dist_ld):
    """1.0 at or inside 1 lunar distance, falling on a log scale to 0.0 at 20 lunar distances."""
    d = np.maximum(np.asarray(dist_ld, dtype=float), 1e-9)
    return np.clip((np.log10(20.0) - np.log10(d)) / np.log10(20.0), 0.0, 1.0)


def size_score(diameter_m):
    """0.0 at 10 m, 0.5 at 100 m, 1.0 at 1 km or larger (log scale)."""
    d = np.maximum(np.asarray(diameter_m, dtype=float), 1e-9)
    return np.clip((np.log10(d) - 1.0) / 2.0, 0.0, 1.0)


def speed_score(v_rel_kms):
    """0.0 at 5 km/s or slower, 1.0 at 30 km/s or faster (linear in between)."""
    v = np.asarray(v_rel_kms, dtype=float)
    return np.clip((v - 5.0) / 25.0, 0.0, 1.0)


# --- Impact energy (context columns; NOT part of the score yet) -----------------------------
ROCK_DENSITY_KG_M3 = 2600.0  # assumption: typical stony asteroid
V_ESCAPE_KMS = 11.2  # Earth's escape speed; an impactor speeds up to at least this
MT_TNT_JOULES = 4.184e15  # one megaton of TNT


def impact_energy_mt(diameter_m, v_inf_kms, density: float = ROCK_DENSITY_KG_M3):
    """Kinetic energy in megatons of TNT if the object hit the Earth: E = 1/2 m v^2.

    Mass assumes a sphere of the given density. Impact speed is sqrt(v_inf^2 + v_escape^2),
    because Earth's gravity adds to the speed an object has far away (v_infinity).
    """
    d = np.asarray(diameter_m, dtype=float)
    v = np.sqrt(np.asarray(v_inf_kms, dtype=float) ** 2 + V_ESCAPE_KMS**2) * 1000.0  # m/s
    mass = np.pi / 6.0 * density * d**3
    return 0.5 * mass * v**2 / MT_TNT_JOULES


def background_interval_years(energy_mt):
    """Years between natural impacts at least this energetic, on average.

    Uses the Palermo-scale background frequency fB = 0.03 * E**-0.8 per year (E in megatons),
    as given on NASA's Palermo scale page. Interval = 1 / fB.
    """
    e = np.asarray(energy_mt, dtype=float)
    with np.errstate(divide="ignore", invalid="ignore"):
        return 1.0 / (0.03 * e**-0.8)


def combine(prox, size, speed):
    """Weighted sum scaled to 0..100. NaN in, NaN out: we never invent a score."""
    return 100.0 * (W_PROXIMITY * prox + W_SIZE * size + W_SPEED * speed)


def add_risk(df: pd.DataFrame) -> pd.DataFrame:
    """Return a copy of df with distances in lunar distances, sizes in metres and the score."""
    out = df.copy()
    # SQLite returns a column that is entirely NULL (for example, no JPL diameters at all)
    # as Python None, which pandas stores as dtype 'object'. Force every numeric column to
    # float so the maths below works even when a whole column is empty.
    for col in ("dist_au", "dist_min_au", "dist_max_au", "v_rel_kms", "v_inf_kms",
                "h_mag", "diameter_km", "diameter_sigma_km"):
        if col in out.columns:
            out[col] = pd.to_numeric(out[col], errors="coerce")
    out["dist_ld"] = out["dist_au"] * AU_TO_LD
    out["dist_min_ld"] = out["dist_min_au"] * AU_TO_LD  # worst case used for scoring

    # Use JPL's diameter when it exists; otherwise estimate it from H.
    estimated = diameter_km_from_h(out["h_mag"])
    out["diameter_km_used"] = out["diameter_km"].where(out["diameter_km"].notna(), estimated)
    out["diameter_source"] = np.where(out["diameter_km"].notna(), "JPL", "estimated from H")
    out.loc[out["diameter_km_used"].isna(), "diameter_source"] = "unknown"
    out["diameter_m"] = out["diameter_km_used"] * 1000.0
    # Uncertainty range from albedo (only meaningful for H-based estimates).
    out["diameter_low_m"] = diameter_km_from_h(out["h_mag"], ALBEDO_BRIGHT) * 1000.0
    out["diameter_high_m"] = diameter_km_from_h(out["h_mag"], ALBEDO_DARK) * 1000.0

    # If the speed at infinity is missing we leave the energy blank instead of guessing it.
    v_inf = out["v_inf_kms"] if "v_inf_kms" in out.columns else pd.Series(np.nan, index=out.index)
    out["impact_energy_mt"] = impact_energy_mt(out["diameter_m"], v_inf)
    out["background_years"] = background_interval_years(out["impact_energy_mt"])

    out["proximity_score"] = proximity_score(out["dist_min_ld"])
    out["size_score"] = size_score(out["diameter_m"])
    out["speed_score"] = speed_score(out["v_rel_kms"])
    out["risk_score"] = combine(out["proximity_score"], out["size_score"], out["speed_score"])
    out["risk_band"] = pd.cut(
        out["risk_score"],
        bins=[-np.inf, BAND_MEDIUM, BAND_HIGH, np.inf],
        labels=["low", "medium", "high"],
        right=False,
    ).astype("object")
    return out
