-- Question: how many trials are there for each combination of phase, status and start year?
-- Result: 55 rows totalling 1,594 trials; starts fall from 222 in 2010 to 104 in 2019, and
-- Phase 3 terminations peak at 15 in 2018.

SELECT
    start_year,
    phase,
    overall_status,
    COUNT(*) AS n_trials
FROM trials
GROUP BY start_year, phase, overall_status
ORDER BY start_year, phase, overall_status;
