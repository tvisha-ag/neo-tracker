"""Streamlit dashboard. Run with:  streamlit run app/dashboard.py"""

import altair as alt
import streamlit as st

from neotracker import db, risk

st.set_page_config(page_title="NEO Tracker", layout="wide")
st.title("Near-Earth Object Tracker")
st.caption(
    "Close approaches from NASA/JPL, ranked by a transparent heuristic score. "
    "This is a learning project, not an official hazard rating."
)

df = db.load_df(db.connect())
if df.empty:
    st.info("No data yet. Run `python -m neotracker.ingest --days 60` in a terminal, then reload.")
    st.stop()

df = risk.add_risk(df)
if df["des"].str.startswith("SYN-").any():
    st.warning("Showing SYNTHETIC demo data (designations start with SYN-). Run a real ingest to replace it.")

with st.sidebar:
    st.header("Filters")
    max_ld = st.slider("Furthest worst-case pass (lunar distances)", 1.0, 20.0, 20.0, 0.5)
    min_risk = st.slider("Minimum risk score", 0, 100, 0)

view = df[(df["dist_min_ld"] <= max_ld) & ((df["risk_score"].fillna(-1) >= min_risk))]
view = view.sort_values("risk_score", ascending=False, na_position="last")

c1, c2, c3 = st.columns(3)
c1.metric("Approaches shown", len(view))
if len(view):
    c2.metric("Closest worst-case pass", f"{view['dist_min_ld'].min():.1f} LD")
    top = view.dropna(subset=["risk_score"]).head(1)
    c3.metric("Highest score", f"{top['risk_score'].iloc[0]:.0f}" if len(top) else "n/a")

st.subheader("Ranked approaches")
st.dataframe(
    view[["des", "cd", "dist_ld", "dist_min_ld", "v_rel_kms", "diameter_m", "diameter_source",
          "impact_energy_mt", "background_years", "risk_score", "risk_band"]].rename(columns={
        "des": "Object", "cd": "Approach", "dist_ld": "Miss (LD)", "dist_min_ld": "Worst case (LD)",
        "v_rel_kms": "Speed (km/s)", "diameter_m": "Diameter (m)", "diameter_source": "Size from",
        "impact_energy_mt": "If it hit (Mt TNT)", "background_years": "Natural impact every (yrs)",
        "risk_score": "Score", "risk_band": "Band"}),
    hide_index=True,
    use_container_width=True,
)

st.subheader("Size versus worst-case distance")
plot = view.dropna(subset=["diameter_m", "risk_score"])
if len(plot):
    chart = (
        alt.Chart(plot)
        .mark_circle(size=90, opacity=0.8)
        .encode(
            x=alt.X("dist_min_ld:Q", title="Worst-case miss distance (lunar distances)"),
            y=alt.Y("diameter_m:Q", title="Diameter (m, log scale)", scale=alt.Scale(type="log")),
            color=alt.Color("risk_band:N", title="Band",
                            scale=alt.Scale(domain=["low", "medium", "high"],
                                            range=["#4c78a8", "#f58518", "#e45756"])),
            tooltip=["des", "cd", "dist_min_ld", "diameter_m", "v_rel_kms", "risk_score"],
        )
        .interactive()
    )
    st.altair_chart(chart, use_container_width=True)
else:
    st.write("Nothing to plot with the current filters.")

with st.expander("How the score works"):
    st.markdown(
        "Score = 40% proximity + 40% size + 20% speed, scaled 0 to 100. Proximity uses the "
        "3-sigma worst-case distance. Size uses JPL's diameter when available, otherwise an "
        "estimate from absolute magnitude H at albedo 0.14. The weights are assumptions."
    )
