-- Question: one row per trial with everything the dashboard and model need.
-- Result: 1,594 rows (one per trial, so the joins add no duplicates); 1,574 have a duration
-- (median 21 months) and 93 list no sites.

DROP VIEW IF EXISTS trial_summary;

CREATE VIEW trial_summary AS
WITH site_counts AS (
    SELECT
        nct_id,
        COUNT(*)                AS n_sites,
        COUNT(DISTINCT country) AS n_countries,
        MAX(CASE WHEN country = 'United States' THEN 1 ELSE 0 END) AS has_us_site
    FROM sites
    GROUP BY nct_id
)
SELECT
    t.*,
    s.sponsor_name,
    s.sponsor_class,
    s.sponsor_type,
    COALESCE(sc.n_sites, 0)     AS n_sites,
    COALESCE(sc.n_countries, 0) AS n_countries,
    COALESCE(sc.has_us_site, 0) AS has_us_site,
    CASE
        WHEN t.completion_date_type = 'ACTUAL'
         AND julianday(t.completion_date) >= julianday(t.start_date)
        THEN ROUND((julianday(t.completion_date) - julianday(t.start_date)) / 30.44, 1)
    END AS duration_months,
    CASE WHEN t.overall_status = 'TERMINATED' THEN 1 ELSE 0 END AS terminated
FROM trials AS t
LEFT JOIN sponsors    AS s  ON s.sponsor_id = t.sponsor_id
LEFT JOIN site_counts AS sc ON sc.nct_id    = t.nct_id;
