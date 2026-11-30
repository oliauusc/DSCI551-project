-- 02_final_indexes.sql
-- Indexes selected for the final production design, based on the notebook's
-- physical-design experiments (artifacts/results/table_performance_experiments.csv).
-- This file intentionally contains ONLY the selected indexes; every candidate
-- that was measured lives separately in 04_index_experiments.sql.
--
-- Structural indexes required by the foreign keys (idx_program_fk_cip4,
-- idx_program_fk_cred_level) are part of 01_create_schema.sql.
--
-- MySQL has no CREATE INDEX IF NOT EXISTS: `python -m src.load_mysql` skips
-- these when already present (information_schema check). Running this file by
-- hand twice simply errors with "Duplicate key name" — safe to ignore.

-- Experiment A winner (design a2_year_admission).
-- Academic year is an equality predicate and admission_rate a range, so the
-- equality column leads. Adding unitid makes the index cover the join key.
-- Measured: loose selectivity 13.54 ms vs 42.46 ms baseline (3.1x);
-- tight selectivity 3.63 ms vs 13.71 ms baseline (3.8x); cost +0.375 MB.
CREATE INDEX idx_iy_year_admission
  ON institution_year (academic_year, admission_rate, unitid);

-- Experiment B winner (design b2_reversed_column_order).
-- cred_level (=3) is the equality, cip4 narrows further, and the leading
-- median_earnings_1yr DESC ordering removes the explicit sort for top-N.
-- Measured: 2.96 ms vs 42.36 ms baseline (14x); cost +6.5 MB over the
-- structural-only design (24.06 MB vs 17.55 MB total index size on program).
CREATE INDEX idx_p_cred_cip_earnings
  ON program (cred_level, cip4, median_earnings_1yr DESC, unitid);
