-- Question: how does final enrolment compare between completed and terminated trials, and how
-- many finished trials still report an estimated (not actual) enrolment?
-- Result: terminated trials have the higher MEAN (451 vs 393) only because of a few huge trials;
-- half of them (77 of 153) enrolled under 50, vs 382 of 1,441 completed. 21 finished trials
-- still say ESTIMATED.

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
