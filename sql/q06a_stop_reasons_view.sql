-- Question: which category does each terminated trial's free-text stop reason fall into?

DROP VIEW IF EXISTS stop_reasons;

CREATE VIEW stop_reasons AS
SELECT
    nct_id,
    CASE
        WHEN why_stopped IS NULL OR TRIM(why_stopped) = '' THEN 'Not given'
        WHEN LOWER(why_stopped) LIKE '%recruit%'
          OR LOWER(why_stopped) LIKE '%enrol%'
          OR LOWER(why_stopped) LIKE '%enroll%'
          OR LOWER(why_stopped) LIKE '%accrual%'               THEN 'Recruitment/enrolment'
        WHEN LOWER(why_stopped) LIKE '%business%'
          OR LOWER(why_stopped) LIKE '%strateg%'
          OR LOWER(why_stopped) LIKE '%sponsor decision%'
          OR LOWER(why_stopped) LIKE '%decision by sponsor%'
          OR LOWER(why_stopped) LIKE '%portfolio%'
          OR LOWER(why_stopped) LIKE '%company decision%'
          OR LOWER(why_stopped) LIKE '%corporate%'             THEN 'Business or strategic'
        WHEN LOWER(why_stopped) LIKE '%efficacy%'
          OR LOWER(why_stopped) LIKE '%futil%'
          OR LOWER(why_stopped) LIKE '%not effective%'
          OR LOWER(why_stopped) LIKE '%endpoint was not met%'
          OR LOWER(why_stopped) LIKE '%group difference%'
          OR LOWER(why_stopped) LIKE '%statistically significant%'
          OR LOWER(why_stopped) LIKE '%low probability%'       THEN 'Efficacy or futility'
        WHEN LOWER(why_stopped) LIKE '%safety%'
          OR LOWER(why_stopped) LIKE '%adverse%'
          OR LOWER(why_stopped) LIKE '%toxicit%'
          OR LOWER(why_stopped) LIKE '%tolerab%'               THEN 'Safety'
        WHEN LOWER(why_stopped) LIKE '%fund%'
          OR LOWER(why_stopped) LIKE '%financ%'
          OR LOWER(why_stopped) LIKE '%grant%'                 THEN 'Funding'
        ELSE 'Other'
    END AS reason_group
FROM trials
WHERE overall_status = 'TERMINATED';
