-- Question: which 10 countries host the most trial sites?

SELECT
    country,
    COUNT(*)               AS n_sites,
    COUNT(DISTINCT nct_id) AS n_trials
FROM sites
WHERE country IS NOT NULL
GROUP BY country
ORDER BY n_sites DESC
LIMIT 10;
