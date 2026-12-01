"""Clean the raw ClinicalTrials.gov JSON and load it into data/trials.db (SQLite).

Run from the project root:  python -m src.build_database
"""

import json
import sqlite3
from collections import Counter
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
RAW_DIR = ROOT / "data" / "raw"
DB_PATH = ROOT / "data" / "trials.db"
SCHEMA_PATH = ROOT / "sql" / "schema.sql"

# A condition is "core" if it contains one of these (case does not matter)...
CORE_TERMS = ["diabet", "obes", "overweight", "prediabet", "insulin resist", "glucose intoleran",
              # added after the conditions review: abbreviations the first list missed
              "t1dm", "t2dm", "type 1 dm", "type 2 dm", "impaired glucose"]
# ...and none of these. Adjusted after the conditions review in step 1.9.
EXCLUDE_TERMS = ["insipidus", "retinopathy", "macular", "foot", "ulcer", "wound"]

# Lead sponsor class from the API -> our three sponsor groups
SPONSOR_GROUPS = {"INDUSTRY": "Industry", "NIH": "Government", "FED": "Government", "OTHER_GOV": "Government"}


def clean_phase(phases):
    """Turn the API's phase list into one label, or None for phases we drop."""
    if phases == ["PHASE2"]:
        return "PHASE2"
    if phases == ["PHASE3"]:
        return "PHASE3"
    if phases == ["PHASE2", "PHASE3"]:
        return "PHASE2_PHASE3"
    return None  # e.g. Phase 1/2


def clean_date(date_text):
    """Return (YYYY-MM-DD, month_only_flag). Month-only dates get day 01."""
    if not date_text:
        return None, None
    if len(date_text) == 7:  # 'YYYY-MM'
        return date_text + "-01", 1
    return date_text, 0


def sponsor_type(sponsor_class):
    """Group the sponsor class into Industry / Government / Academic/other."""
    return SPONSOR_GROUPS.get(sponsor_class, "Academic/other")


def clean_has_dmc(value):
    """True -> 1, False -> 0, missing -> None."""
    return None if value is None else int(value)


def is_core_condition(condition):
    """True if the condition is about diabetes or obesity and not an excluded topic."""
    text = condition.lower()
    return any(t in text for t in CORE_TERMS) and not any(t in text for t in EXCLUDE_TERMS)


def load_studies():
    """Read every raw page and return one list of all studies."""
    studies = []
    for page in sorted(RAW_DIR.glob("page_*.json")):
        studies += json.loads(page.read_text(encoding="utf-8"))["studies"]
    return studies


def parse_study(study):
    """Pull the fields we need out of one study. Returns (trial, sponsor, sites, conditions)."""
    p = study.get("protocolSection", {})
    ident = p.get("identificationModule", {})
    status = p.get("statusModule", {})
    design = p.get("designModule", {})
    info = design.get("designInfo", {})
    lead = p.get("sponsorCollaboratorsModule", {}).get("leadSponsor", {})
    nct_id = ident.get("nctId")

    start_date, start_month_only = clean_date(status.get("startDateStruct", {}).get("date"))
    trial = {
        "nct_id": nct_id,
        "brief_title": ident.get("briefTitle"),
        "overall_status": status.get("overallStatus"),
        "why_stopped": status.get("whyStopped"),
        "phase": clean_phase(design.get("phases", [])),
        "start_date": start_date,
        "start_date_is_month_only": start_month_only,
        "start_year": int(start_date[:4]) if start_date else None,
        "primary_completion_date": clean_date(status.get("primaryCompletionDateStruct", {}).get("date"))[0],
        "completion_date": clean_date(status.get("completionDateStruct", {}).get("date"))[0],
        "completion_date_type": status.get("completionDateStruct", {}).get("type"),
        "enrollment_count": design.get("enrollmentInfo", {}).get("count"),
        "enrollment_type": design.get("enrollmentInfo", {}).get("type"),
        "allocation": info.get("allocation"),
        "intervention_model": info.get("interventionModel"),
        "masking": info.get("maskingInfo", {}).get("masking"),
        "primary_purpose": info.get("primaryPurpose"),
        "n_arms": len(p.get("armsInterventionsModule", {}).get("armGroups", [])),
        "has_dmc": clean_has_dmc(p.get("oversightModule", {}).get("oversightHasDmc")),
        "sponsor_name": lead.get("name"),  # swapped for sponsor_id before loading
    }
    sponsor = {"sponsor_name": lead.get("name"), "sponsor_class": lead.get("class"),
               "sponsor_type": sponsor_type(lead.get("class"))}
    sites = [{"nct_id": nct_id, "facility": loc.get("facility"), "city": loc.get("city"),
              "country": loc.get("country")}
             for loc in p.get("contactsLocationsModule", {}).get("locations", [])]
    conditions = sorted(set(p.get("conditionsModule", {}).get("conditions", [])))
    return trial, sponsor, sites, conditions


def clean_all(studies):
    """Apply the keep/drop rules. Returns kept trials, sponsors, sites, conditions and drop counts."""
    trials, sponsors, sites, conditions = [], {}, [], []
    dropped = Counter()
    seen_ids = set()
    for study in studies:
        trial, sponsor, trial_sites, trial_conditions = parse_study(study)
        if trial["nct_id"] in seen_ids:
            dropped["duplicate"] += 1
            continue
        seen_ids.add(trial["nct_id"])
        if trial["phase"] is None:
            dropped["wrong phase"] += 1
            continue
        if not any(is_core_condition(c) for c in trial_conditions):
            dropped["off-topic condition"] += 1
            continue
        trials.append(trial)
        sponsors[sponsor["sponsor_name"]] = sponsor
        sites += trial_sites
        conditions += [{"nct_id": trial["nct_id"], "condition": c} for c in trial_conditions]
    return trials, list(sponsors.values()), sites, conditions, dropped


def write_database(trials, sponsors, sites, conditions):
    """Create trials.db fresh from schema.sql and load the four tables."""
    DB_PATH.unlink(missing_ok=True)
    conn = sqlite3.connect(DB_PATH)
    conn.execute("PRAGMA foreign_keys = ON")
    conn.executescript(SCHEMA_PATH.read_text(encoding="utf-8"))

    sponsors_df = pd.DataFrame(sponsors)
    sponsors_df.insert(0, "sponsor_id", range(1, len(sponsors_df) + 1))
    trials_df = pd.DataFrame(trials)
    # Replace each sponsor name with its sponsor_id (the foreign key)
    name_to_id = dict(zip(sponsors_df["sponsor_name"], sponsors_df["sponsor_id"]))
    trials_df["sponsor_id"] = trials_df.pop("sponsor_name").map(name_to_id)

    # Parents before children, so the foreign keys always point at existing rows
    sponsors_df.to_sql("sponsors", conn, if_exists="append", index=False)
    trials_df.to_sql("trials", conn, if_exists="append", index=False)
    pd.DataFrame(sites).to_sql("sites", conn, if_exists="append", index=False)
    pd.DataFrame(conditions).to_sql("conditions", conn, if_exists="append", index=False)
    # Create the two views the dashboard reads (saved queries, not extra data)
    for view_file in ["q00_trial_summary_view.sql", "q06a_stop_reasons_view.sql"]:
        conn.executescript((ROOT / "sql" / view_file).read_text(encoding="utf-8"))
    conn.commit()
    return conn


def main():
    studies = load_studies()
    trials, sponsors, sites, conditions, dropped = clean_all(studies)
    conn = write_database(trials, sponsors, sites, conditions)

    print(f"Studies read:  {len(studies)}")
    print(f"Trials kept:   {len(trials)}")
    print(f"Trials dropped: {sum(dropped.values())}  {dict(dropped)}")
    for table in ["trials", "sponsors", "sites", "conditions"]:
        print(f"  {table:<11} {conn.execute(f'SELECT COUNT(*) FROM {table}').fetchone()[0]} rows")
    conn.close()


if __name__ == "__main__":
    main()
