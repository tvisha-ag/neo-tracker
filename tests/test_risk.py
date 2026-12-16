import numpy as np
import pandas as pd
import pytest

from neotracker.config import AU_TO_LD
from neotracker.risk import (
    add_risk,
    combine,
    diameter_km_from_h,
    proximity_score,
    size_score,
    speed_score,
)


def test_au_to_ld_constant():
    assert AU_TO_LD == pytest.approx(389.17, abs=0.01)


def test_diameter_h22_is_about_140_metres():
    # Well-known rule of thumb: H = 22 is roughly a 140 m asteroid at albedo 0.14.
    assert diameter_km_from_h(22.0) * 1000 == pytest.approx(141.4, rel=0.02)


def test_lower_h_means_bigger():
    assert diameter_km_from_h(18.0) > diameter_km_from_h(25.0)


def test_darker_surface_means_bigger_estimate():
    assert diameter_km_from_h(22.0, 0.05) > diameter_km_from_h(22.0, 0.25)


def test_component_scores_hit_their_anchor_points():
    assert proximity_score(1.0) == pytest.approx(1.0)
    assert proximity_score(0.2) == pytest.approx(1.0)  # inside 1 LD is capped at 1
    assert proximity_score(20.0) == pytest.approx(0.0)
    assert proximity_score(np.sqrt(20.0)) == pytest.approx(0.5)
    assert size_score(10.0) == pytest.approx(0.0)
    assert size_score(100.0) == pytest.approx(0.5)
    assert size_score(1000.0) == pytest.approx(1.0)
    assert speed_score(5.0) == pytest.approx(0.0)
    assert speed_score(17.5) == pytest.approx(0.5)
    assert speed_score(30.0) == pytest.approx(1.0)


def test_combine_range():
    assert combine(0, 0, 0) == 0
    assert combine(1, 1, 1) == pytest.approx(100.0)


def _frame(**overrides):
    base = {"des": ["A"], "dist_au": [0.01], "dist_min_au": [0.009], "dist_max_au": [0.011],
            "v_rel_kms": [15.0], "h_mag": [22.0], "diameter_km": [np.nan]}
    base.update({k: [v] for k, v in overrides.items()})
    return pd.DataFrame(base)


def test_closer_scores_higher():
    near = add_risk(_frame(dist_min_au=0.002)).loc[0, "risk_score"]
    far = add_risk(_frame(dist_min_au=0.04)).loc[0, "risk_score"]
    assert near > far


def test_bigger_scores_higher():
    big = add_risk(_frame(h_mag=18.0)).loc[0, "risk_score"]
    small = add_risk(_frame(h_mag=27.0)).loc[0, "risk_score"]
    assert big > small


def test_uses_jpl_diameter_when_present():
    out = add_risk(_frame(diameter_km=0.5)).loc[0]
    assert out["diameter_m"] == pytest.approx(500.0)
    assert out["diameter_source"] == "JPL"


def test_estimates_from_h_when_diameter_missing():
    out = add_risk(_frame()).loc[0]
    assert out["diameter_source"] == "estimated from H"
    assert out["diameter_low_m"] < out["diameter_m"] < out["diameter_high_m"]


def test_impact_energy_100m_object_is_about_37_megatons():
    from neotracker.risk import impact_energy_mt

    # Worked by hand: mass = pi/6 * 2600 * 100^3 = 1.36e9 kg; speed = sqrt(10^2 + 11.2^2) = 15.0 km/s;
    # E = 0.5 * m * v^2 = 1.53e17 J = 36.7 megatons.
    assert impact_energy_mt(100.0, 10.0) == pytest.approx(36.7, rel=0.01)


def test_impact_energy_scales_with_diameter_cubed_and_speed():
    from neotracker.risk import impact_energy_mt

    assert impact_energy_mt(200.0, 10.0) == pytest.approx(8 * impact_energy_mt(100.0, 10.0))
    assert impact_energy_mt(100.0, 25.0) > impact_energy_mt(100.0, 5.0)


def test_background_interval_matches_palermo_formula():
    from neotracker.risk import background_interval_years

    assert background_interval_years(1.0) == pytest.approx(1 / 0.03)  # 1 Mt: about every 33 years
    assert background_interval_years(100.0) > background_interval_years(1.0)  # bigger = rarer


def test_add_risk_includes_energy_columns_and_nan_when_size_unknown():
    ok = add_risk(_frame(v_inf_kms=10.0)).loc[0]
    assert ok["impact_energy_mt"] > 0 and ok["background_years"] > 0
    unknown = add_risk(_frame(v_inf_kms=10.0, h_mag=np.nan)).loc[0]
    assert np.isnan(unknown["impact_energy_mt"])


def test_missing_v_inf_gives_blank_energy_but_still_scores():
    out = add_risk(_frame()).loc[0]  # this helper frame has no v_inf_kms column
    assert np.isnan(out["impact_energy_mt"])
    assert not np.isnan(out["risk_score"])


def test_column_of_all_none_stays_numeric():
    # Real regression: SQLite returns an all-NULL column (no JPL diameters) as dtype 'object'.
    df = _frame().astype({"diameter_km": object})
    df["diameter_km"] = [None]
    out = add_risk(df)
    assert out["diameter_m"].dtype == "float64"
    assert out.loc[0, "diameter_source"] == "estimated from H"
    np.sqrt(out["diameter_m"])  # the operation that crashed the chart code


def test_missing_size_gives_nan_not_a_made_up_score():
    out = add_risk(_frame(h_mag=np.nan)).loc[0]
    assert out["diameter_source"] == "unknown"
    assert np.isnan(out["risk_score"])


def test_worst_case_distance_is_what_gets_scored():
    out = add_risk(_frame(dist_au=0.04, dist_min_au=0.002)).loc[0]
    assert out["dist_min_ld"] < out["dist_ld"]
    assert out["proximity_score"] > 0.9  # driven by the 3-sigma minimum, not the nominal miss


def test_bands_cover_all_scores():
    df = pd.concat([_frame(h_mag=h, dist_min_au=d) for h, d in [(17, 0.0007), (22, 0.01), (28, 0.05)]],
                   ignore_index=True)
    bands = add_risk(df)["risk_band"].tolist()
    assert set(bands) <= {"low", "medium", "high"}
    assert bands[0] == "high" and bands[2] == "low"
