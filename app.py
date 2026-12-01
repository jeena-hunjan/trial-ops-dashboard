"""Streamlit entry point: page setup, sidebar filters and navigation.

Run from the project root:  streamlit run app.py
"""

import streamlit as st

from src.db import load_trial_summary

st.set_page_config(page_title="Clinical Trial Ops Dashboard", layout="wide")

# The three pages; Streamlit lists them in the sidebar
pg = st.navigation([
    st.Page("app_pages/overview.py", title="Portfolio overview"),
    st.Page("app_pages/recruitment.py", title="Recruitment and timelines"),
    st.Page("app_pages/risk_model.py", title="Early-termination risk"),
])

trials = load_trial_summary()

# Sidebar filters: defined here, so they apply to every page
st.sidebar.header("Filters")
phases = st.sidebar.multiselect("Phase", ["Phase 2", "Phase 2/3", "Phase 3"],
                                default=["Phase 2", "Phase 2/3", "Phase 3"])
sponsor_types = st.sidebar.multiselect("Sponsor type", ["Industry", "Academic/other", "Government"],
                                       default=["Industry", "Academic/other", "Government"])
years = st.sidebar.slider("Start year", 2010, 2019, (2010, 2019))

# Keep only the trials that match every filter
filtered = trials[
    trials["phase_label"].isin(phases)
    & trials["sponsor_type"].isin(sponsor_types)
    & trials["start_year"].between(years[0], years[1])
]
st.session_state["filtered"] = filtered  # the pages read this
st.sidebar.caption(f"{len(filtered):,} of {len(trials):,} trials selected")

if filtered.empty:
    st.warning("No trials match these filters. Widen the filters in the sidebar.")
    st.stop()  # stop here, so the pages never receive an empty table

pg.run()
