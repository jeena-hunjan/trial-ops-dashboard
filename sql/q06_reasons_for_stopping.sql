-- Question: among terminated trials, what are the most common reasons for stopping?

SELECT
    reason_group,
    COUNT(*) AS n_trials,
    ROUND(100.0 * COUNT(*) / SUM(COUNT(*)) OVER (), 1) AS pct_of_terminated
FROM stop_reasons
GROUP BY reason_group
ORDER BY n_trials DESC;
