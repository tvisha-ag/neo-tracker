# Learning notes

Short explanations of every idea in the code, so you can defend each choice in an interview or a professor email.

## Vocabulary

- **au (astronomical unit):** about 149.6 million km, the Earth-Sun distance. 0.05 au is about 7.5 million km.
- **LD (lunar distance):** 384,400 km. 1 au is about 389 LD, so the API's default 0.05 au window is about 19.5 LD.
- **H (absolute magnitude):** brightness if the object sat 1 au from both Sun and Earth. Lower H means brighter, which usually means bigger.
- **Albedo:** the share of sunlight a surface reflects. Unknown for most asteroids, so any diameter from H has a range.
- **3-sigma:** a statistical bound. `dist_min` is the closest the pass could plausibly be given orbit uncertainty, which is why we score the worst case.
- **Close approach is not an impact.** Almost every row has no chance of hitting Earth.

## Why these design choices

1. **SQLite with a primary key on (des, jd).** Re-running an ingest updates rows instead of duplicating them. Tested in `test_db.py`.
2. **Raw responses are saved to `data/raw/`.** Any number in a report can be traced back to the exact download.
3. **Fixtures are synthetic and labelled.** Tests never depend on the internet, and fake objects can never be mistaken for real ones.
4. **Scores are NaN when size is unknown.** Inventing a number hides uncertainty.
5. **Log scales for size and distance.** A 1 km body is not 100 times scarier than a 10 m body by a linear rule, but it is orders of magnitude more energetic. Log scales keep the scoring readable.

## Your next steps (in order)

1. Run the live ingest, open `data/neo.sqlite`, and look at the first 5 rows. Compare one object against JPL's own page.
2. Commit with real messages, for example "Add JPL fetcher with retries", not "update".
3. Exploration: histogram of H, scatter of distance against speed, approaches per week, share of rows with a JPL diameter, and a check for duplicates. Save 5 charts in `notebooks/`.
4. Read Chesley et al. (2002) and write 5 lines on how the Palermo scale differs from your score.
5. Classifier (v0.2): predict the hazardous label from orbital elements only. Never feed in the quantities that define the label, or accuracy will look perfect for the wrong reason (label leakage). Split by time, not at random, and report precision and recall, since hazardous objects are rare.

## First commands for GitHub

```bash
git init
git add .
git commit -m "Add NEO tracker foundation: fetcher, SQLite storage, risk score, dashboard, tests"
git branch -M main
git remote add origin https://github.com/tvisha-ag/neo-tracker.git   # create the empty repo on github.com first
git push -u origin main
```
