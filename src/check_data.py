"""Automated checks on data/trials.db and the saved model files.

Run from the project root:  python -m src.check_data
Prints PASS or FAIL for each check, then a summary. Exits with error code 1 if any check fails.
"""

import json
import sqlite3
import sys
from pathlib import Path

from src.model_data import BANNED  # the same banned list the training script uses

ROOT = Path(__file__).resolve().parent.parent
DB_PATH = ROOT / "data" / "trials.db"
MODEL_PATH = ROOT / "models" / "termination_model.joblib"
METRICS_PATH = ROOT / "models" / "metrics.json"

# Numbers recorded in CLAUDE.md (step 1.9). After a new download, update them there, in the README and here.
EXPECTED_TRIALS = 1594
EXPECTED_TERMINATED = 153

TABLES = ["trials", "sponsors", "sites", "conditions"]
VIEWS = ["trial_summary", "stop_reasons"]


def query(sql):
    """Run a query and return all rows. Read-only, so a missing database is an error, not a new empty file."""
    conn = sqlite3.connect(DB_PATH.as_uri() + "?mode=ro", uri=True)
    try:
        return conn.execute(sql).fetchall()
    finally:
        conn.close()


def count(sql):
    """Run a query that returns a single number."""
    return query(sql)[0][0]


def check_tables_and_views():
    """All four tables and both views exist"""
    found = {name for (name,) in query("SELECT name FROM sqlite_master WHERE type IN ('table', 'view')")}
    missing = [name for name in TABLES + VIEWS if name not in found]
    return not missing, f"missing: {missing}" if missing else "4 tables and 2 views found"


def check_no_duplicate_trials():
    """No duplicate nct_id in trials"""
    rows, distinct = query("SELECT COUNT(*), COUNT(DISTINCT nct_id) FROM trials")[0]
    return rows == distinct, f"{rows} rows, {distinct} distinct nct_id"


def check_status_and_phase():
    """Every status and phase is an allowed value"""
    bad = count("""SELECT COUNT(*) FROM trials
                   WHERE overall_status IS NULL OR overall_status NOT IN ('COMPLETED', 'TERMINATED')
                      OR phase IS NULL OR phase NOT IN ('PHASE2', 'PHASE3', 'PHASE2_PHASE3')""")
    return bad == 0, f"{bad} trials with another status or phase"


def check_start_years():
    """Every start_year is between 2010 and 2019"""
    bad = count("SELECT COUNT(*) FROM trials WHERE start_year IS NULL OR start_year NOT BETWEEN 2010 AND 2019")
    return bad == 0, f"{bad} trials outside 2010-2019"


def check_no_orphans():
    """Every site and condition belongs to an existing trial"""
    orphan_sites = count("SELECT COUNT(*) FROM sites s LEFT JOIN trials t ON t.nct_id = s.nct_id WHERE t.nct_id IS NULL")
    orphan_conds = count("SELECT COUNT(*) FROM conditions c LEFT JOIN trials t ON t.nct_id = c.nct_id WHERE t.nct_id IS NULL")
    return orphan_sites + orphan_conds == 0, f"{orphan_sites} orphan sites, {orphan_conds} orphan conditions"


def check_no_negative_durations():
    """No negative duration_months in trial_summary"""
    bad = count("SELECT COUNT(*) FROM trial_summary WHERE duration_months < 0")
    return bad == 0, f"{bad} negative durations"


def check_counts_match_plan():
    """Trial and terminated counts match CLAUDE.md"""
    trials, terminated = query("SELECT COUNT(*), SUM(overall_status = 'TERMINATED') FROM trials")[0]
    ok = trials == EXPECTED_TRIALS and terminated == EXPECTED_TERMINATED
    return ok, (f"{trials} trials (expected {EXPECTED_TRIALS}), "
                f"{terminated} terminated (expected {EXPECTED_TERMINATED})")


def check_model_files_exist():
    """Model and metrics files exist"""
    missing = [p.name for p in (MODEL_PATH, METRICS_PATH) if not p.exists()]
    return not missing, f"missing: {missing}" if missing else "both files found"


def load_metrics():
    return json.loads(METRICS_PATH.read_text(encoding="utf-8"))


def check_no_banned_inputs():
    """Main model inputs contain no banned columns"""
    features = load_metrics()["main_features"]
    leaked = sorted(set(features) & set(BANNED))
    if not features:
        return False, "no input columns listed in metrics.json"
    return not leaked, f"banned columns used: {leaked}" if leaked else f"{len(features)} inputs, none banned"


def check_auroc_range():
    """Every AUROC in metrics.json is between 0 and 1"""
    m = load_metrics()
    values = [m["tree_model"]["cv_auroc"]]
    for r in m["results"].values():
        values += [r["test_auroc"], r["cv_auroc"], *r["test_auroc_ci95"]]
    bad = [v for v in values if not 0 <= v <= 1]
    return not bad, f"out of range: {bad}" if bad else f"{len(values)} values checked"


CHECKS = [check_tables_and_views, check_no_duplicate_trials, check_status_and_phase, check_start_years,
          check_no_orphans, check_no_negative_durations, check_counts_match_plan,
          check_model_files_exist, check_no_banned_inputs, check_auroc_range]


def main():
    failures = 0
    for number, check in enumerate(CHECKS, start=1):
        try:
            passed, reason = check()
        except Exception as error:  # a check that cannot run counts as a failure, and the rest still run
            passed, reason = False, f"could not run ({error})"
        print(f"{number:2d}. {'PASS' if passed else 'FAIL'}  {check.__doc__}: {reason}")
        failures += not passed
    print(f"\nSummary: {len(CHECKS) - failures} of {len(CHECKS)} checks passed.")
    sys.exit(1 if failures else 0)


if __name__ == "__main__":
    main()
