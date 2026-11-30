-- 03_integrity_checks.sql
-- Post-load integrity checks for the seven-table schema. Every `violations`
-- value should be 0; the coverage queries describe what actually loaded.
--   mysql -u <user> -p college_scorecard < sql/03_integrity_checks.sql

USE college_scorecard;

-- ---- Keys, referential integrity, value domains ----------------------------

SELECT 'orphan institution_year (no institution)' AS check_name, COUNT(*) AS violations
FROM institution_year AS y
LEFT JOIN institution AS i ON i.unitid = y.unitid
WHERE i.unitid IS NULL
UNION ALL
SELECT 'orphan program rows (no institution)', COUNT(*)
FROM program AS p
LEFT JOIN institution AS i ON i.unitid = p.unitid
WHERE i.unitid IS NULL
UNION ALL
SELECT 'orphan program rows (unknown cip4)', COUNT(*)
FROM program AS p
LEFT JOIN field AS f ON f.cip4 = p.cip4
WHERE f.cip4 IS NULL
UNION ALL
SELECT 'orphan program rows (unknown cred_level)', COUNT(*)
FROM program AS p
LEFT JOIN credential_level AS c ON c.cred_level = p.cred_level
WHERE c.cred_level IS NULL
UNION ALL
SELECT 'duplicate program natural keys', COUNT(*)
FROM (SELECT unitid, cip4, cred_level FROM program
      GROUP BY unitid, cip4, cred_level HAVING COUNT(*) > 1) AS d
UNION ALL
SELECT 'duplicate institution_year keys', COUNT(*)
FROM (SELECT unitid, academic_year FROM institution_year
      GROUP BY unitid, academic_year HAVING COUNT(*) > 1) AS d
UNION ALL
SELECT 'institutions with unknown ownership', COUNT(*)
FROM institution
WHERE ownership_id NOT IN (1, 2, 3)
UNION ALL
SELECT 'admission rates outside [0, 1]', COUNT(*)
FROM institution_year
WHERE admission_rate IS NOT NULL AND (admission_rate < 0 OR admission_rate > 1)
UNION ALL
SELECT 'completion rates outside [0, 1]', COUNT(*)
FROM institution_year
WHERE completion_rate_4yr IS NOT NULL AND (completion_rate_4yr < 0 OR completion_rate_4yr > 1)
UNION ALL
SELECT 'negative graduates or debt', COUNT(*)
FROM program
WHERE (graduates IS NOT NULL AND graduates < 0)
   OR (median_debt IS NOT NULL AND median_debt < 0);

-- ---- Coverage (NULL = suppressed or not reported by Scorecard) --------------

SELECT
  COUNT(*)                        AS institutions,
  SUM(state_code IS NULL)         AS state_missing,
  SUM(median_earnings_10yr IS NULL) AS earnings_10yr_missing,
  SUM(median_earnings_6yr IS NULL)  AS earnings_6yr_missing,
  SUM(grad_debt_median IS NULL)     AS grad_debt_missing
FROM institution;

SELECT
  COUNT(*)                        AS institution_year_rows,
  SUM(admission_rate IS NULL)     AS admission_missing,
  SUM(net_price IS NULL)          AS net_price_missing,
  SUM(completion_rate_4yr IS NULL) AS completion_missing
FROM institution_year;

SELECT
  COUNT(*)                       AS program_rows,
  SUM(graduates IS NULL)         AS graduates_missing,
  SUM(median_debt IS NULL)       AS debt_missing,
  SUM(median_earnings_1yr IS NULL) AS earnings_1yr_missing
FROM program;

-- ---- Row counts per table ---------------------------------------------------

SELECT 'state' AS table_name, COUNT(*) AS row_count FROM state
UNION ALL SELECT 'ownership', COUNT(*) FROM ownership
UNION ALL SELECT 'institution', COUNT(*) FROM institution
UNION ALL SELECT 'institution_year', COUNT(*) FROM institution_year
UNION ALL SELECT 'field', COUNT(*) FROM field
UNION ALL SELECT 'credential_level', COUNT(*) FROM credential_level
UNION ALL SELECT 'program', COUNT(*) FROM program;
