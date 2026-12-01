-- Question: what is the median time from start to completion, in months, for each phase?
-- Result: median 18.1 months for Phase 2, 21.5 for Phase 3 and 26.9 for Phase 2/3 (1,574 trials
-- with an actual completion date); matches the pandas median of the same data.

WITH durations AS (
    SELECT
        phase,
        julianday(completion_date) - julianday(start_date) AS duration_days
    FROM trials
    WHERE start_date IS NOT NULL
      AND completion_date IS NOT NULL
      AND completion_date_type = 'ACTUAL'
),
ranked AS (
    SELECT
        phase,
        duration_days,
        ROW_NUMBER() OVER (PARTITION BY phase ORDER BY duration_days) AS rn,
        COUNT(*)     OVER (PARTITION BY phase)                        AS n
    FROM durations
    WHERE duration_days >= 0
)
SELECT
    phase,
    n AS n_trials,
    ROUND(AVG(duration_days) / 30.44, 1) AS median_months
FROM ranked
WHERE rn IN ((n + 1) / 2, (n + 2) / 2)   -- one middle row if n is odd, two if even
GROUP BY phase, n
ORDER BY phase;
