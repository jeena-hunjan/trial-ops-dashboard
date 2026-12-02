-- Question: what share of trials were terminated, by phase and sponsor type?

SELECT
    t.phase,
    s.sponsor_type,
    COUNT(*) AS n_trials,
    SUM(CASE WHEN t.overall_status = 'TERMINATED' THEN 1 ELSE 0 END) AS n_terminated,
    ROUND(100.0 * AVG(CASE WHEN t.overall_status = 'TERMINATED' THEN 1 ELSE 0 END), 1) AS pct_terminated
FROM trials AS t
JOIN sponsors AS s ON s.sponsor_id = t.sponsor_id
GROUP BY t.phase, s.sponsor_type
ORDER BY t.phase, pct_terminated DESC;
