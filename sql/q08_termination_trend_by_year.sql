-- Question: for each start year, what is the termination rate, how did it change from the
-- previous year, and what is the running total of trials?
-- Result: rates sit between 5.6% and 11.2% except 2018 (21.1%, 27 of 128), where business
-- cancellations cluster (Sanofi 6 trials, Allergan 3); 2018 falls in the model's test years.

WITH yearly AS (
    SELECT
        start_year,
        COUNT(*) AS n_trials,
        ROUND(100.0 * AVG(CASE WHEN overall_status = 'TERMINATED' THEN 1 ELSE 0 END), 1) AS pct_terminated
    FROM trials
    GROUP BY start_year
)
SELECT
    start_year,
    n_trials,
    pct_terminated,
    ROUND(pct_terminated - LAG(pct_terminated) OVER (ORDER BY start_year), 1) AS change_vs_previous_year,
    SUM(n_trials) OVER (ORDER BY start_year) AS cumulative_trials
FROM yearly
ORDER BY start_year;
