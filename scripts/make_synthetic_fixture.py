"""Generate a SYNTHETIC sample in the JPL CAD response format for offline tests and demos.

Every designation starts with 'SYN-' so it can never be mistaken for a real object.
Run: python scripts/make_synthetic_fixture.py
"""

import json
import random
from datetime import datetime, timedelta
from pathlib import Path

random.seed(42)  # fixed seed: the file is identical every time
MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]
FIELDS = ["des", "orbit_id", "jd", "cd", "dist", "dist_min", "dist_max", "v_rel", "v_inf",
          "t_sigma_f", "h", "diameter", "diameter_sigma", "fullname"]
base = datetime(2026, 12, 14)
rows = []
for i in range(1, 31):
    when = base + timedelta(days=random.uniform(0, 60), minutes=random.randint(0, 1439))
    jd = 2440587.5 + (when - datetime(1970, 1, 1)).total_seconds() / 86400.0  # Unix epoch -> Julian date
    dist = random.uniform(0.001, 0.05)
    h = random.uniform(17.0, 28.5)
    v = random.uniform(3.0, 30.0)
    has_diam = random.random() < 0.3
    diam = 1329.0 / (0.14 ** 0.5) * 10 ** (-h / 5) if has_diam else ""  # diameter in km
    cd = f"{when.year}-{MONTHS[when.month - 1]}-{when.day:02d} {when.hour:02d}:{when.minute:02d}"
    rows.append([
        f"SYN-{i:03d}", str(random.randint(1, 80)), f"{jd:.6f}", cd,
        f"{dist:.8f}", f"{dist * random.uniform(0.85, 1.0):.8f}", f"{dist * random.uniform(1.0, 1.2):.8f}",
        f"{v:.4f}", f"{v - random.uniform(0.1, 0.5):.4f}", f"{random.uniform(0.01, 3):.2f}",
        f"{h:.2f}", f"{diam:.4f}" if diam != "" else "", "" if diam == "" else "0.0100",
        f"      (SYN-{i:03d})",
    ])
rows.sort(key=lambda r: float(r[2]))
payload = {"signature": {"source": "SYNTHETIC test data in the NASA/JPL CAD format", "version": "1.5"},
           "count": str(len(rows)), "fields": FIELDS, "data": rows}
out = Path(__file__).resolve().parents[1] / "tests" / "fixtures" / "cad_sample_synthetic.json"
out.write_text(json.dumps(payload, indent=1))
print(f"wrote {out} with {len(rows)} synthetic rows")
