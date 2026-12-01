-- Question: among terminated trials, what are the most common reasons for stopping?
-- Result: recruitment/enrolment is the top reason (38 of 153, 24.8%), then business/strategic
-- (31, 20.3%); only 10 (6.5%) stopped for efficacy or futility. 8 of the 17 safety stops share
-- one identical "liver safety" text, so they likely come from a single drug programme.

SELECT
    reason_group,
    COUNT(*) AS n_trials,
    ROUND(100.0 * COUNT(*) / SUM(COUNT(*)) OVER (), 1) AS pct_of_terminated
FROM stop_reasons
GROUP BY reason_group
ORDER BY n_trials DESC;
