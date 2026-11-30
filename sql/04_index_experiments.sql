-- 04_index_experiments.sql
-- EXPERIMENTAL INDEX DESIGNS ONLY — DO NOT APPLY TO PRODUCTION.
-- These are the exact candidate designs measured by the notebook's physical
-- design experiments (notebook sections 13-14). The winners that DO belong in
-- production are in 02_final_indexes.sql. The structural FK indexes required
-- by 01_create_schema.sql must exist before dropping experiment indexes below
-- (InnoDB otherwise adopts an experiment index for FK enforcement and refuses
-- to drop it with error 1553).
--
-- Measured results (median warm-cache ms, artifacts/results/table_performance_experiments.csv):
--   Experiment A tight:  a0 13.71 | a1 3.65 | a2 3.63 | a3 4.07
--   Experiment A loose:  a0 42.46 | a1 16.02 | a2 13.54 | a3 15.45
--   Experiment B:        b0 42.36 | b1 6.47 | b2 2.96 | b3 3.94
-- Every alternative returned the identical result set (result_hash check).

USE college_scorecard;

-- ---------------------------------------------------------------------------
-- Experiment A query — selectivity and composite-index column order
-- ---------------------------------------------------------------------------
-- Candidate designs (one at a time, benchmark after each ANALYZE TABLE):
--   a0_baseline           (none)
--   a1_admission          CREATE INDEX idx_iy_admission       ON institution_year (admission_rate);
--   a2_year_admission     CREATE INDEX idx_iy_year_admission  ON institution_year (academic_year, admission_rate, unitid);
--   a3_admission_year     CREATE INDEX idx_iy_admission_year  ON institution_year (admission_rate, academic_year, unitid);

EXPLAIN
SELECT i.unitid, i.name, y.admission_rate, i.median_earnings_10yr
FROM institution_year y
JOIN institution i ON i.unitid = y.unitid
WHERE y.academic_year = 2022
  AND y.admission_rate < 0.15
  AND i.median_earnings_10yr > 60000
ORDER BY i.median_earnings_10yr DESC;

EXPLAIN ANALYZE
SELECT i.unitid, i.name, y.admission_rate, i.median_earnings_10yr
FROM institution_year y
JOIN institution i ON i.unitid = y.unitid
WHERE y.academic_year = 2022
  AND y.admission_rate < 0.15   -- tight; rerun with 0.80 (loose)
  AND i.median_earnings_10yr > 60000  -- tight; rerun with 30000 (loose)
ORDER BY i.median_earnings_10yr DESC;

-- ---------------------------------------------------------------------------
-- Experiment B query — filtering, ordering, and top-N retrieval
-- ---------------------------------------------------------------------------
-- Candidate designs (one at a time, benchmark after each ANALYZE TABLE):
--   b0_structural_cip_index   (only the FK index idx_program_fk_cip4)
--   b1_cip_cred               CREATE INDEX idx_p_cip_cred            ON program (cip4, cred_level);
--   b2_reversed_column_order  CREATE INDEX idx_p_cred_cip_earnings   ON program (cred_level, cip4, median_earnings_1yr DESC, unitid);
--   b3_cip_cred_earnings      CREATE INDEX idx_p_cip_cred_earnings   ON program (cip4, cred_level, median_earnings_1yr DESC, unitid);

EXPLAIN
SELECT p.unitid, i.name, p.cip4, p.cred_level, p.median_earnings_1yr, p.median_debt
FROM program p
JOIN institution i ON i.unitid = p.unitid
WHERE p.cip4 = '5202' AND p.cred_level = 3 AND p.median_earnings_1yr IS NOT NULL
ORDER BY p.median_earnings_1yr DESC
LIMIT 20;

EXPLAIN ANALYZE
SELECT p.unitid, i.name, p.cip4, p.cred_level, p.median_earnings_1yr, p.median_debt
FROM program p
JOIN institution i ON i.unitid = p.unitid
WHERE p.cip4 = '5202' AND p.cred_level = 3 AND p.median_earnings_1yr IS NOT NULL
ORDER BY p.median_earnings_1yr DESC
LIMIT 20;

-- ---------------------------------------------------------------------------
-- Cleanup — remove every experimental index (keeps the structural FK indexes)
-- ---------------------------------------------------------------------------
DROP INDEX idx_iy_admission          ON institution_year;
DROP INDEX idx_iy_year_admission     ON institution_year;
DROP INDEX idx_iy_admission_year     ON institution_year;
DROP INDEX idx_p_cip_cred            ON program;
DROP INDEX idx_p_cred_cip_earnings   ON program;
DROP INDEX idx_p_cip_cred_earnings   ON program;
-- If a rebuild is wanted from the experiment states only, re-create with:
--   CREATE INDEX idx_iy_admission ON institution_year (admission_rate);
--   ... (see candidate list above)
