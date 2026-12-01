"""Page 2: recruitment and timelines. Every chart is drawn from the sidebar-filtered trials."""

import altair as alt
import pandas as pd
import streamlit as st

from src.db import STATUS_COLOURS, STATUS_DOMAIN, load_sites, load_stop_reasons, read_sql_text

df = st.session_state["filtered"]
status_colour = alt.Scale(domain=STATUS_DOMAIN, range=STATUS_COLOURS)
NEUTRAL = "#00b894"  # single-series charts that are not about status


def show_sql(name):
    """An expander under a chart showing the SQL file behind it."""
    with st.expander("Show the SQL"):
        st.caption("This SQL gives the all-trials version; the chart above follows the sidebar filters.")
        st.code(read_sql_text(name), language="sql")


st.title("Recruitment and timelines")

# --- 1. Duration, completed vs terminated ---
st.subheader("How long trials ran")
cols = st.columns(2)
max_months = df["duration_months"].max()
for col, status in zip(cols, STATUS_DOMAIN):
    part = df[(df["status_label"] == status) & df["duration_months"].notna()]
    hist = alt.Chart(part).mark_bar(color=STATUS_COLOURS[STATUS_DOMAIN.index(status)]).encode(
        x=alt.X("duration_months:Q", bin=alt.Bin(step=6, extent=[0, max_months + 6]),
                title="Duration (months, start to actual completion)"),
        y=alt.Y("count():Q", title="Number of trials"),
        tooltip=[alt.Tooltip("duration_months:Q", bin=alt.Bin(step=6), title="Months"),
                 alt.Tooltip("count():Q", title="Trials")],
    ).properties(title=f"{status} (n = {len(part):,}, median {part['duration_months'].median():.1f} months)")
    col.altair_chart(hist, width="stretch")
st.caption("Bars are 6-month bands. Trials without an actual completion date are left out.")
show_sql("q03_median_duration_by_phase")

# --- 2. Enrolment by status (log scale) ---
st.subheader("How many people trials enrolled")
enrol = df[df["enrollment_count"] > 0]
box = alt.Chart(enrol).mark_boxplot(extent="min-max", size=40).encode(
    x=alt.X("status_label:N", title="Status"),
    y=alt.Y("enrollment_count:Q", scale=alt.Scale(type="log"), title="Participants enrolled (log scale)"),
    color=alt.Color("status_label:N", scale=status_colour, legend=None),
)
st.altair_chart(box, width="stretch")
medians = enrol.groupby("status_label")["enrollment_count"].median()
st.caption("Final (actual) enrolment, as the registry keeps only the latest record. Each step up the axis is "
           "10 times bigger. Medians: " + ", ".join(f"{s} {m:,.0f}" for s, m in medians.items()) + ".")
show_sql("q04_enrolment_completed_vs_terminated")

# --- 3. Median duration by site band, for each phase ---
st.subheader("Do trials with more sites run longer?")
BANDS = ["0 (none listed)", "1", "2-10", "11-50", "51+"]
banded = df.assign(site_band=pd.cut(df["n_sites"], [-1, 0, 1, 10, 50, float("inf")], labels=BANDS))
by_band = (banded.groupby(["phase_label", "site_band"], observed=True)
                 .agg(n_trials=("nct_id", "count"), median_months=("duration_months", "median"))
                 .reset_index())
phase_cols = st.columns(by_band["phase_label"].nunique())
for col, (phase, part) in zip(phase_cols, by_band.groupby("phase_label")):
    bars = alt.Chart(part).mark_bar(color=NEUTRAL, cornerRadiusTopLeft=4, cornerRadiusTopRight=4).encode(
        x=alt.X("site_band:N", sort=BANDS, title="Number of sites", axis=alt.Axis(labelAngle=0)),
        y=alt.Y("median_months:Q", title="Median duration (months)"),
        tooltip=[alt.Tooltip("site_band:N", title="Sites"), alt.Tooltip("n_trials:Q", title="Trials"),
                 alt.Tooltip("median_months:Q", title="Median months", format=".1f")],
    ).properties(title=phase)
    col.altair_chart(bars, width="stretch")
st.caption("Shown per phase because Phase 3 trials have more sites and run longer anyway. "
           "Hover for the number of trials in each bar; ignore bars based on only a few trials.")
show_sql("q05_sites_countries_duration")

# --- 4. Reasons for stopping ---
st.subheader("Why terminated trials stopped")
reasons = load_stop_reasons()
reasons = reasons[reasons["nct_id"].isin(df["nct_id"])]
if reasons.empty:
    st.info("No terminated trials in the current selection.")
else:
    counts = reasons["reason_group"].value_counts().rename_axis("reason").reset_index(name="n_trials")
    counts["pct"] = (100 * counts["n_trials"] / counts["n_trials"].sum()).round(1)
    bars = alt.Chart(counts).mark_bar(color=STATUS_COLOURS[1], cornerRadiusTopRight=4, cornerRadiusBottomRight=4).encode(
        x=alt.X("n_trials:Q", title="Number of terminated trials"),
        y=alt.Y("reason:N", sort="-x", title=None),
        tooltip=[alt.Tooltip("reason:N", title="Reason"), alt.Tooltip("n_trials:Q", title="Trials"),
                 alt.Tooltip("pct:Q", title="% of terminated", format=".1f")],
    )
    st.altair_chart(bars, width="stretch")
    st.caption(f"Based on {len(reasons)} terminated trials. Reasons are free text typed by sponsors, "
               "grouped by keywords; the first matching group wins.")
show_sql("q06a_stop_reasons_view")

# --- 5. Top 10 countries by number of sites ---
st.subheader("Countries hosting the most sites")
sites = load_sites()
sites = sites[sites["nct_id"].isin(df["nct_id"])]
top = (sites.groupby("country").agg(n_sites=("nct_id", "size"), n_trials=("nct_id", "nunique"))
            .nlargest(10, "n_sites").reset_index())
bars = alt.Chart(top).mark_bar(color=NEUTRAL, cornerRadiusTopRight=4, cornerRadiusBottomRight=4).encode(
    x=alt.X("n_sites:Q", title="Number of trial sites"),
    y=alt.Y("country:N", sort="-x", title=None),
    tooltip=[alt.Tooltip("country:N", title="Country"), alt.Tooltip("n_sites:Q", title="Sites", format=","),
             alt.Tooltip("n_trials:Q", title="Trials")],
)
st.altair_chart(bars, width="stretch")
st.caption("Sites are counted from each trial's final record. One large trial can add hundreds of sites.")
show_sql("q07_top_countries")
