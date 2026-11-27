"""Download diabetes and obesity trials from the ClinicalTrials.gov API v2.

Saves each page of results as raw JSON in data/raw/, so the cleaning step
can be re-run without downloading again.

Run from the project root:  python -m src.fetch_trials
"""

import json
import time
from pathlib import Path

import requests

# Use the computer's own trusted certificates (as the browser does). Needed on
# machines where antivirus software (e.g. Norton) inspects secure web traffic.
# Optional: if truststore is not installed, Python's built-in certificates are used.
try:
    import truststore
    truststore.inject_into_ssl()
except ImportError:
    pass

API_URL = "https://clinicaltrials.gov/api/v2/studies"

# Folder for the raw pages, built from this file's location so it works on any computer
RAW_DIR = Path(__file__).resolve().parent.parent / "data" / "raw"

# The same filters as the browser link in CLAUDE.md step 1.6
PARAMS = {
    "query.cond": "diabetes OR obesity",
    "filter.overallStatus": "COMPLETED,TERMINATED",
    "filter.advanced": (
        "AREA[StudyType]INTERVENTIONAL "
        "AND AREA[Phase](PHASE2 OR PHASE3) "
        "AND AREA[StartDate]RANGE[2010-01-01,2019-12-31]"
    ),
    "pageSize": 1000,  # the API's maximum per page
    "countTotal": "true",  # ask for totalCount on the first page
    "format": "json",
}


def fetch_all_pages():
    """Download every page of results and save each one as a JSON file."""
    RAW_DIR.mkdir(parents=True, exist_ok=True)

    # Delete pages from any earlier run, so old files cannot get mixed in
    for old_file in RAW_DIR.glob("page_*.json"):
        old_file.unlink()

    params = dict(PARAMS)  # a copy, so we can add pageToken without changing PARAMS
    page_number = 1
    running_total = 0

    while True:
        response = requests.get(API_URL, params=params, timeout=60)
        response.raise_for_status()  # stop with a clear error if the API refuses
        data = response.json()

        if page_number == 1:
            print(f"API says {data.get('totalCount')} trials match")

        # Save this page exactly as received
        out_path = RAW_DIR / f"page_{page_number:03d}.json"
        out_path.write_text(json.dumps(data), encoding="utf-8")

        n_studies = len(data.get("studies", []))
        running_total += n_studies
        print(f"Page {page_number}: {n_studies} studies (running total {running_total})")

        # No nextPageToken means this was the last page
        token = data.get("nextPageToken")
        if not token:
            break

        params["pageToken"] = token
        page_number += 1
        time.sleep(1)  # be polite to the API: wait 1 second between requests

    print(f"Done: {running_total} studies saved in {page_number} file(s) in {RAW_DIR}")


if __name__ == "__main__":
    fetch_all_pages()
