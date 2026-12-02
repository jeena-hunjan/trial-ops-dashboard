-- Question: how many trials are there for each combination of phase, status and start year?

SELECT
    start_year,
    phase,
    overall_status,
    COUNT(*) AS n_trials
FROM trials
GROUP BY start_year, phase, overall_status
ORDER BY start_year, phase, overall_status;
