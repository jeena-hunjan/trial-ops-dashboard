"""Small helpers for reading the SQLite database and the saved .sql files."""

import sqlite3
from pathlib import Path

import pandas as pd
import streamlit as st

# Readable names for the phase codes, used on screen only
PHASE_LABELS = {"PHASE2": "Phase 2", "PHASE2_PHASE3": "Phase 2/3", "PHASE3": "Phase 3"}

# Shown in captions; must match the date in README.md
SNAPSHOT_DATE = "27 November 2026"

# One fixed colour per status on every chart (colour-blind-safe blue/orange pair)
STATUS_DOMAIN = ["Completed", "Terminated"]
STATUS_COLOURS = ["#257de0", "#f47230"]

# Paths built from this file's location, so they work on Windows and on Linux (Streamlit Cloud)
ROOT = Path(__file__).resolve().parent.parent
DB_PATH = ROOT / "data" / "trials.db"
SQL_DIR = ROOT / "sql"


def get_connection():
    """Open a connection to data/trials.db."""
    return sqlite3.connect(DB_PATH)


def read_sql_text(name):
    """Return the text of sql/<name>.sql (used by the app's 'Show the SQL' boxes)."""
    return (SQL_DIR / f"{name}.sql").read_text(encoding="utf-8")


def run_sql_file(name, params=None):
    """Run the query in sql/<name>.sql and return the result as a DataFrame."""
    conn = get_connection()
    try:
        return pd.read_sql_query(read_sql_text(name), conn, params=params)
    finally:
        conn.close()  # always close, even if the query fails


def read_table(sql):
    """Run a short SQL statement and return the result as a DataFrame."""
    conn = get_connection()
    try:
        return pd.read_sql_query(sql, conn)
    finally:
        conn.close()


@st.cache_data  # read once, then reuse the stored result on every click
def load_trial_summary():
    """One row per trial (the trial_summary view), plus a readable phase label."""
    df = read_table("SELECT * FROM trial_summary")
    df["phase_label"] = df["phase"].map(PHASE_LABELS)
    df["status_label"] = df["overall_status"].str.title()  # COMPLETED -> Completed
    return df


@st.cache_data
def load_stop_reasons():
    """One row per terminated trial with its reason category (the stop_reasons view)."""
    return read_table("SELECT * FROM stop_reasons")


@st.cache_data
def load_sites():
    """One row per trial site: which trial it belongs to and its country."""
    return read_table("SELECT nct_id, country FROM sites")
