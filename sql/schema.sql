-- Database schema for the Clinical Trial Operations Dashboard.
-- Drops old tables first (children before parents) so the build can be re-run safely.
DROP TABLE IF EXISTS sites;
DROP TABLE IF EXISTS conditions;
DROP TABLE IF EXISTS trials;
DROP TABLE IF EXISTS sponsors;

CREATE TABLE sponsors (
    sponsor_id    INTEGER PRIMARY KEY,
    sponsor_name  TEXT NOT NULL UNIQUE,
    sponsor_class TEXT,
    sponsor_type  TEXT
);

CREATE TABLE trials (
    nct_id                   TEXT PRIMARY KEY,
    brief_title              TEXT,
    overall_status           TEXT NOT NULL,
    why_stopped              TEXT,
    phase                    TEXT NOT NULL,
    start_date               TEXT,
    start_date_is_month_only INTEGER,
    start_year               INTEGER,
    primary_completion_date  TEXT,
    completion_date          TEXT,
    completion_date_type     TEXT,
    enrollment_count         INTEGER,
    enrollment_type          TEXT,
    allocation               TEXT,
    intervention_model       TEXT,
    masking                  TEXT,
    primary_purpose          TEXT,
    n_arms                   INTEGER,
    has_dmc                  INTEGER,
    sponsor_id               INTEGER REFERENCES sponsors (sponsor_id)
);

CREATE TABLE sites (
    site_id  INTEGER PRIMARY KEY,
    nct_id   TEXT NOT NULL REFERENCES trials (nct_id),
    facility TEXT,
    city     TEXT,
    country  TEXT
);

CREATE TABLE conditions (
    nct_id    TEXT NOT NULL REFERENCES trials (nct_id),
    condition TEXT NOT NULL,
    PRIMARY KEY (nct_id, condition)
);
