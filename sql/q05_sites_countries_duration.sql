-- Question: within each phase, do trials with more sites run longer?
-- Result: no: within Phase 2 and Phase 3, single-site trials have the longest medians (23.0 and
-- 27.0 months); multi-site bands run 15-23 months. Phase 2/3 bands above 10 sites hold 1-2 trials.

WITH site_counts AS (
    SELECT nct_id, COUNT(*) AS n_sites, COUNT(DISTINCT country) AS n_countries
    FROM sites
    GROUP BY nct_id
),
banded AS (
    SELECT
        t.phase,
        COALESCE(sc.n_sites, 0)     AS n_sites,
        COALESCE(sc.n_countries, 0) AS n_countries,
        CASE WHEN t.completion_date_type = 'ACTUAL'
             THEN julianday(t.completion_date) - julianday(t.start_date) END AS duration_days,
        CASE
            WHEN COALESCE(sc.n_sites, 0) = 0  THEN '0 (none listed)'
            WHEN sc.n_sites = 1               THEN '1'
            WHEN sc.n_sites <= 10             THEN '2-10'
            WHEN sc.n_sites <= 50             THEN '11-50'
            ELSE '51+'
        END AS site_band
    FROM trials AS t
    LEFT JOIN site_counts AS sc ON sc.nct_id = t.nct_id
),
ranked AS (
    SELECT
        *,
        ROW_NUMBER()         OVER (PARTITION BY phase, site_band ORDER BY duration_days NULLS LAST) AS rn,
        COUNT(duration_days) OVER (PARTITION BY phase, site_band)                                  AS n_dur
    FROM banded
)
SELECT
    phase,
    site_band,
    COUNT(*)                   AS n_trials,
    ROUND(AVG(n_countries), 1) AS avg_countries,
    ROUND(AVG(CASE WHEN duration_days IS NOT NULL
                    AND rn IN ((n_dur + 1) / 2, (n_dur + 2) / 2)
                   THEN duration_days END) / 30.44, 1) AS median_duration_months
FROM ranked
GROUP BY phase, site_band
ORDER BY phase, MIN(n_sites);
