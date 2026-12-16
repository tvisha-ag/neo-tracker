# NEO Tracker

Fetches near-Earth object close-approach data from NASA/JPL, stores it in SQLite, ranks it with a transparent risk score, and shows it in a Streamlit dashboard.

> **Status: version 0.1.** The pipeline runs on live NASA data and is spot-checked against NASA's own table (see Validation). The risk score is a learning heuristic, **not** an official hazard rating.

![Dashboard](docs/dashboard.png)

## Quick start

```bash
python -m venv .venv
source .venv/bin/activate          # Windows PowerShell: .venv\Scripts\Activate.ps1
pip install -e ".[dev,app,explore]"
pytest -q                          # 39 tests should pass

python -m neotracker.ingest --days 365   # download real data from NASA/JPL
python -m neotracker.explore             # make charts + summary in docs/figures/
streamlit run app/dashboard.py           # interactive dashboard
```

Want to try it without internet? `python -m neotracker.ingest --from-file tests/fixtures/cad_sample_synthetic.json` loads synthetic demo data (every object is named `SYN-xxx`, and the dashboard says so).

## Findings

Snapshot taken on 14 Dec 2026: **162 close approaches** from 14 Dec 2026 to 13 Dec 2027, all within 0.05 au (about 19.5 lunar distances).

- **Small objects dominate.** Median absolute magnitude H is 25.8 and the median estimated diameter is 25 m. The largest is 4953 at about 3,750 m.
- **Almost all sizes are estimates.** Only 2% of rows (about 3 objects) come with a JPL-supplied diameter. The rest are estimated from H, with an uncertainty from unknown albedo (for 2026 XT4, NASA's table gives 7.3 to 16 m, matching this project's formula).
- **Most approaches score low.** Of 162, 88 are low, 65 medium and 9 high (about 6%). The median score is 23 and the maximum is 96.
- **Extremes in this window:** closest worst-case pass is 2020 SN6 at 0.17 lunar distances (4 Oct 2027); fastest is 137108 at 26.3 km/s.
- **Proximity can dominate the score.** A roughly 10 m object (2026 XT4) scored 40, "medium", purely because it passed inside 1 lunar distance. This is a known weakness of the current weights.

### Charts

| | |
| --- | --- |
| ![H histogram](docs/figures/1_h_histogram.png) | ![Distance vs speed](docs/figures/2_distance_vs_speed.png) |
| ![Weekly counts](docs/figures/3_weekly_counts.png) | ![Top diameter ranges](docs/figures/4_top_diameter_ranges.png) |
| ![Score components](docs/figures/5_score_components.png) | |

## Validation

On 14 Dec 2026 I compared object 2026 XT4 with NASA's CNEOS close-approach table. The date (01:00), distance (0.00151 au), relative speed (4.92 km/s) and H (27.8) matched, and NASA's diameter range (7.3 to 16 m) equals this project's estimate at albedo 0.25 and 0.05. This is a spot check of one object, not a full audit. The test suite also includes regression tests for a bug found on live data: when no object has a JPL diameter, SQLite returns an all-empty column that broke the charts.

## How it works

```
JPL CAD API  ->  fetch.py (download + parse)  ->  db.py (SQLite)  ->  risk.py (score)  ->  dashboard.py / explore.py
```

| File | Job |
| --- | --- |
| `src/neotracker/fetch.py` | Build the query, download with retries, turn JSON into clean rows |
| `src/neotracker/db.py` | Store rows; re-running never duplicates (primary key is object + approach time) |
| `src/neotracker/risk.py` | Diameter estimate and the 0 to 100 score |
| `src/neotracker/ingest.py` | Command-line download or load from file |
| `src/neotracker/explore.py` | 5 charts and a summary of the stored data |
| `app/dashboard.py` | Ranked table, scatter plot, filters |

## The risk score

Score = 40% proximity + 40% size + 20% speed, each scaled 0 to 1, total 0 to 100.

- **Proximity** uses the 3-sigma worst-case miss distance: 1 at or inside 1 lunar distance, 0 at 20.
- **Size** uses JPL's diameter when given, else `D = 1329 / sqrt(albedo) * 10^(-H/5)` with albedo 0.14. It is 0 at 10 m and 1 at 1 km.
- **Speed**: 0 at 5 km/s, 1 at 30 km/s.
- Missing size gives no score instead of an invented one.

The weights and thresholds are assumptions listed in `risk.py`. A close approach is not an impact; NASA's Torino and Palermo scales use impact probability, which this score does not.

## Limitations

- The weights are not calibrated against any impact-risk data.
- Diameters estimated from H carry a large albedo uncertainty (`risk.py` computes a low/high range; showing it on the dashboard is on the roadmap).
- The data covers only objects already discovered. Predicted future approaches exist only for known objects.
- This is a snapshot from one day, not a long-term statistical study.

## Roadmap

- [x] Live ingest from the JPL close-approach API
- [x] Validate one object against NASA's CNEOS table
- [x] Exploration charts and summary
- [ ] Compare the score with the Palermo-scale approach (Chesley et al., 2002) and revisit the weights
- [ ] Hazardous-object classifier with a time-based split and precision-recall evaluation
- [ ] Show the diameter range on the dashboard
- [ ] 3D orbit viewer, validated against JPL Horizons

## Data and credit

Close-approach data: NASA/JPL Solar System Dynamics, [SBDB Close-Approach Data API](https://ssd-api.jpl.nasa.gov/doc/cad.html). MIT licence.
# NEO Tracker

Fetches near-Earth object close-approach data from NASA/JPL, stores it in SQLite, ranks it with a transparent risk score, and shows it in a Streamlit dashboard.

> **Status: version 0.1.** The pipeline runs on live NASA data and is spot-checked against NASA's own table (see Validation). The risk score is a learning heuristic, **not** an official hazard rating.

![Dashboard](docs/dashboard.png)

## Quick start

```bash
python -m venv .venv
source .venv/bin/activate          # Windows PowerShell: .venv\Scripts\Activate.ps1
pip install -e ".[dev,app,explore]"
pytest -q                          # 34 tests should pass

python -m neotracker.ingest --days 365   # download real data from NASA/JPL
python -m neotracker.explore             # make charts + summary in docs/figures/
streamlit run app/dashboard.py           # interactive dashboard
```

Want to try it without internet? `python -m neotracker.ingest --from-file tests/fixtures/cad_sample_synthetic.json` loads synthetic demo data (every object is named `SYN-xxx`, and the dashboard says so).

## Findings

Snapshot taken on 14 Dec 2026: **162 close approaches** from 14 Dec 2026 to 13 Dec 2027, all within 0.05 au (about 19.5 lunar distances).

- **Small objects dominate.** Median absolute magnitude H is 25.8 and the median estimated diameter is 25 m. The largest is 4953 at about 3,750 m.
- **Almost all sizes are estimates.** Only 2% of rows (about 3 objects) come with a JPL-supplied diameter. The rest are estimated from H, with an uncertainty from unknown albedo (for 2026 XT4, NASA's table gives 7.3 to 16 m, matching this project's formula).
- **Most approaches score low.** Of 162, 88 are low, 65 medium and 9 high (about 6%). The median score is 23 and the maximum is 96.
- **Extremes in this window:** closest worst-case pass is 2020 SN6 at 0.17 lunar distances (4 Oct 2027); fastest is 137108 at 26.3 km/s.
- **Proximity can dominate the score.** A roughly 10 m object (2026 XT4) scored 40, "medium", purely because it passed inside 1 lunar distance. This is a known weakness of the current weights.

### Charts

| | |
| --- | --- |
| ![H histogram](docs/figures/1_h_histogram.png) | ![Distance vs speed](docs/figures/2_distance_vs_speed.png) |
| ![Weekly counts](docs/figures/3_weekly_counts.png) | ![Top diameter ranges](docs/figures/4_top_diameter_ranges.png) |
| ![Score components](docs/figures/5_score_components.png) | |

## Validation

On 14 Dec 2026 I compared object 2026 XT4 with NASA's CNEOS close-approach table. The date (01:00), distance (0.00151 au), relative speed (4.92 km/s) and H (27.8) matched, and NASA's diameter range (7.3 to 16 m) equals this project's estimate at albedo 0.25 and 0.05. This is a spot check of one object, not a full audit. The test suite also includes regression tests for a bug found on live data: when no object has a JPL diameter, SQLite returns an all-empty column that broke the charts.

## How it works

```
JPL CAD API  ->  fetch.py (download + parse)  ->  db.py (SQLite)  ->  risk.py (score)  ->  dashboard.py / explore.py
```

| File | Job |
| --- | --- |
| `src/neotracker/fetch.py` | Build the query, download with retries, turn JSON into clean rows |
| `src/neotracker/db.py` | Store rows; re-running never duplicates (primary key is object + approach time) |
| `src/neotracker/risk.py` | Diameter estimate and the 0 to 100 score |
| `src/neotracker/ingest.py` | Command-line download or load from file |
| `src/neotracker/explore.py` | 5 charts and a summary of the stored data |
| `app/dashboard.py` | Ranked table, scatter plot, filters |

## The risk score

Score = 40% proximity + 40% size + 20% speed, each scaled 0 to 1, total 0 to 100.

- **Proximity** uses the 3-sigma worst-case miss distance: 1 at or inside 1 lunar distance, 0 at 20.
- **Size** uses JPL's diameter when given, else `D = 1329 / sqrt(albedo) * 10^(-H/5)` with albedo 0.14. It is 0 at 10 m and 1 at 1 km.
- **Speed**: 0 at 5 km/s, 1 at 30 km/s.
- Missing size gives no score instead of an invented one.

The weights and thresholds are assumptions listed in `risk.py`. A close approach is not an impact; NASA's Torino and Palermo scales use impact probability, which this score does not.

### Impact energy (context columns, not part of the score)

The dashboard also shows two columns that give the numbers a physical meaning:

- **If it hit (Mt TNT):** kinetic energy `E = 1/2 m v^2`. Mass assumes a sphere at 2,600 kg/m3 (an assumption). Impact speed is `sqrt(v_inf^2 + 11.2^2)` km/s, because Earth's gravity adds to an object's speed.
- **Natural impact every (yrs):** how often nature delivers an impact at least this energetic, from the Palermo-scale background frequency `fB = 0.03 * E^(-0.8)` per year (E in megatons), as given on NASA's Palermo scale page.

The Palermo scale itself also needs an impact probability. Close-approach data does not contain one, and NASA's Sentry system supplies it only for objects with a non-zero impact probability, so this project does not compute a Palermo value.

## Limitations

- The weights are not calibrated against any impact-risk data.
- Diameters estimated from H carry a large albedo uncertainty (`risk.py` computes a low/high range; showing it on the dashboard is on the roadmap).
- The data covers only objects already discovered. Predicted future approaches exist only for known objects.
- This is a snapshot from one day, not a long-term statistical study.

## Roadmap

- [x] Live ingest from the JPL close-approach API
- [x] Validate one object against NASA's CNEOS table
- [x] Exploration charts and summary
- [x] Add impact energy and the Palermo background-frequency context
- [ ] Read Chesley et al. (2002) and revisit the score weights using energy instead of separate size and speed terms
- [ ] Hazardous-object classifier with a time-based split and precision-recall evaluation
- [ ] Show the diameter range on the dashboard
- [ ] 3D orbit viewer, validated against JPL Horizons

## Data and credit

Close-approach data: NASA/JPL Solar System Dynamics, [SBDB Close-Approach Data API](https://ssd-api.jpl.nasa.gov/doc/cad.html). MIT licence.
