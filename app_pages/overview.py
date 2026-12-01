"""Page 1: portfolio overview. Everything is calculated from the sidebar-filtered trials."""

import altair as alt
import pandas as pd
import streamlit as st

from src.db import SNAPSHOT_DATE, STATUS_COLOURS, STATUS_DOMAIN, read_sql_text

df = st.session_state["filtered"]
status_colour = alt.Scale(domain=STATUS_DOMAIN, range=STATUS_COLOURS)

st.title("Portfolio overview")

# --- Headline numbers ---
median_months = df["duration_months"].median()  # pandas skips trials with no duration
col1, col2, col3 = st.columns(3)
col1.metric("Trials", f"{len(df):,}")
col2.metric("Terminated", f"{df['terminated'].mean() * 100:.1f}%",
            help="Share of trials with final status Terminated rather than Completed.")
col3.metric("Median duration", "–" if pd.isna(median_months) else f"{median_months:.1f} months",
            help="Start to actual completion date. Trials without an actual completion date are left out.")
st.caption(f"Source: ClinicalTrials.gov, downloaded {SNAPSHOT_DATE}. Interventional Phase 2–3 "
           "diabetes and obesity trials started 2010–2019.")

# --- Trials by start year, coloured by status ---
st.subheader("Trials by start year")
by_year = df.groupby(["start_year", "status_label"]).size().reset_index(name="n_trials")
chart = alt.Chart(by_year).mark_bar(cornerRadiusTopLeft=4, cornerRadiusTopRight=4).encode(
    x=alt.X("start_year:O", title="Start year", axis=alt.Axis(labelAngle=0)),
    y=alt.Y("n_trials:Q", title="Number of trials"),
    color=alt.Color("status_label:N", title="Status", scale=status_colour),
    order=alt.Order("status_label:N"),  # Completed at the bottom, Terminated on top
    tooltip=[alt.Tooltip("start_year:O", title="Start year"), alt.Tooltip("status_label:N", title="Status"),
             alt.Tooltip("n_trials:Q", title="Trials")],
)
st.altair_chart(chart, width="stretch")
with st.expander("Show the SQL"):
    st.caption("The SQL behind this chart, for all trials (the chart itself follows the sidebar filters).")
    st.code(read_sql_text("q01_counts_by_phase_status_year"), language="sql")

# --- Termination by phase and sponsor type ---
st.subheader("Termination by phase and sponsor type")
table = (df.groupby(["phase_label", "sponsor_type"])
           .agg(trials=("nct_id", "count"), terminated=("terminated", "sum"))
           .reset_index())
table["pct_terminated"] = (100 * table["terminated"] / table["trials"]).round(1)
st.dataframe(
    table.sort_values(["phase_label", "pct_terminated"], ascending=[True, False]),
    hide_index=True,
    column_config={"phase_label": "Phase", "sponsor_type": "Sponsor type", "trials": "Trials",
                   "terminated": "Terminated", "pct_terminated": st.column_config.NumberColumn("% terminated", format="%.1f%%")},
)
st.caption("Rates based on fewer than about 30 trials are unreliable: one trial more or less moves them a lot.")
with st.expander("Show the SQL"):
    st.caption("The SQL behind this table, for all trials (the table itself follows the sidebar filters).")
    st.code(read_sql_text("q02_termination_by_phase_sponsor"), language="sql")
