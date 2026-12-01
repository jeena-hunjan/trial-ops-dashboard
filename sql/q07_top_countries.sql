-- Question: which 10 countries host the most trial sites?
-- Result: the United States dominates (21,427 sites across 775 trials), then Japan (3,242) and
-- Canada (2,262); sites span 85 countries and none has a missing country.

SELECT
    country,
    COUNT(*)               AS n_sites,
    COUNT(DISTINCT nct_id) AS n_trials
FROM sites
WHERE country IS NOT NULL
GROUP BY country
ORDER BY n_sites DESC
LIMIT 10;
