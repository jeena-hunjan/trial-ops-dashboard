"""Small helpers for reading the SQLite database and the saved .sql files."""

import sqlite3
from pathlib import Path

import pandas as pd
import streamlit as st

# Readable names for the phase codes, used on screen only
PHASE_LABELS = {"PHASE2": "Phase 2", "PHASE2_PHASE3": "Phase 2/3", "PHASE3": "Phase 3"}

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
    return df
