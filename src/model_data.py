"""Model data: which columns the model may use, loading them, and the time-based split.

The allowed and banned lists follow CLAUDE.md section 12 (leakage rules).
"""

TARGET = "terminated"

# Known when a trial starts (section 12.2)
CATEGORICAL = ["phase", "sponsor_type", "allocation", "masking", "intervention_model", "primary_purpose"]
NUMERIC = ["n_arms", "has_dmc"]

# Comparison model only: these come from the final record, so they may carry outcome information
SITE_COUNTS = ["n_sites", "n_countries"]  # log-transformed in the pipeline
SITE_FLAGS = ["has_us_site"]

# Never allowed as inputs (section 12.3): the answer itself, or only known at the end
BANNED = ["overall_status", "terminated", "why_stopped", "enrollment_count", "enrollment_type",
          "completion_date", "primary_completion_date", "completion_date_type", "duration_months",
          "nct_id", "brief_title", "sponsor_name", "sponsor_id"]

# Time-based split (section 12.4): learn from the past, test on the future
TRAIN_YEARS = (2010, 2016)
TEST_YEARS = (2017, 2019)


def load_model_data():
    """One row per trial with only the allowed columns, start_year and the target."""
    from src.db import read_table  # imported here, so scripts that only need the lists above skip Streamlit
    columns = CATEGORICAL + NUMERIC + SITE_COUNTS + SITE_FLAGS + ["start_year", TARGET]
    df = read_table(f"SELECT {', '.join(columns)} FROM trial_summary")
    df[CATEGORICAL] = df[CATEGORICAL].fillna("MISSING")  # a missing design value becomes its own category
    return df


def split_by_year(df):
    """Train = trials started 2010-2016, test = 2017-2019. No shuffling across the line."""
    train = df[df["start_year"].between(*TRAIN_YEARS)]
    test = df[df["start_year"].between(*TEST_YEARS)]
    return train, test


def check_no_banned(feature_names):
    """Stop with an error if any banned column has slipped into the model inputs."""
    leaked = sorted(set(feature_names) & set(BANNED))
    if leaked:
        raise ValueError(f"Banned (leaking) columns in the model inputs: {leaked}")
