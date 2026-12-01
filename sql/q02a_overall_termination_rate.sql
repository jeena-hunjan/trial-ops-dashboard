-- Question: what share of all trials were terminated?
-- Result: 153 of 1,594 trials (9.6%) were terminated.

SELECT
    COUNT(*) AS n_trials,
    SUM(CASE WHEN overall_status = 'TERMINATED' THEN 1 ELSE 0 END) AS n_terminated,
    ROUND(100.0 * AVG(CASE WHEN overall_status = 'TERMINATED' THEN 1 ELSE 0 END), 1) AS pct_terminated
FROM trials;
