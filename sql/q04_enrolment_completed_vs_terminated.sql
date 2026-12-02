-- Question: how does final enrolment compare between completed and terminated trials, and how
-- many finished trials still report an estimated (not actual) enrolment?

SELECT
    overall_status,
    COUNT(*)                         AS n_trials,
    ROUND(AVG(enrollment_count), 0)  AS mean_enrolled,
    MIN(enrollment_count)            AS min_enrolled,
    MAX(enrollment_count)            AS max_enrolled,
    SUM(CASE WHEN enrollment_count < 50 THEN 1 ELSE 0 END)        AS n_under_50,
    SUM(CASE WHEN enrollment_type = 'ESTIMATED' THEN 1 ELSE 0 END) AS n_still_estimated
FROM trials
GROUP BY overall_status;
