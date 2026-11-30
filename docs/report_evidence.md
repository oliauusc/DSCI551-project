# Report evidence map

Where each rubric item's evidence lives: notebook section, SQL file, exported
table, figure, or query plan. Notebook references are section numbers in the
single final notebook, `notebook/DSCI_551_Final_Project_Notebook.ipynb`
(sections 0–14 = MySQL pipeline and experiments; section 15 = Firestore demo;
sections 16–17 = manifest and interpretation notes).

| Rubric area | Notebook section | SQL / code | Exported evidence |
|---|---|---|---|
| Raw acquisition & checksums | MySQL §2 | downloader in notebook | `artifacts/metadata/raw_file_manifest.csv` |
| Cleaning & suppression → NULL | MySQL §3 | notebook §3 cell | `artifacts/results/table_cleaning_summary.csv`, `02_cleaned_data/*.csv` (Drive) |
| Data validation & missingness | MySQL §4 | asserts in §4 | `table_missingness.csv`, `fig_data_missingness.png`, `table_year_coverage.csv`, `fig_year_coverage.png` |
| Seven-table schema, keys, constraints | MySQL §6 | `sql/01_create_schema.sql` (= `sql/notebook_generated/01_create_schema.sql`) | `fig_er_diagram.png` |
| Reproducible load | MySQL §7 | `src/load_mysql.py` (idempotent; `--rebuild` for destructive) | loader console output |
| Database size audit | MySQL §8 | `sql/03_integrity_checks.sql` | `table_database_row_counts.csv`, `table_database_storage.csv`, `fig_database_row_counts.png` |
| Q1 public earnings by state | MySQL §10 | `sql/notebook_generated/q1_public_earnings_by_state.sql`; `src/queries.py` | `table_q1_….csv`, `fig_q1_….png` |
| Q2 cost & debt by state × ownership | MySQL §10 | `q2_….sql`; app **Trends** page | `table_q2_….csv`, `fig_q2_….png` |
| Q3 selective high earners | MySQL §10 | `q3_….sql`; app **Institution Explorer** (Q3 equivalent, parameterized) | `table_q3_….csv`, `fig_q3_….png` |
| Q4 tuition trend | MySQL §10 | `q4_….sql`; app **Trends** | `table_q4_….csv`, `fig_q4_….png` |
| Q5 bachelor's fields | MySQL §10 | `q5_….sql` | `table_q5_….csv`, `fig_q5_….png` |
| Q6 programs at institution | MySQL §10 | `q6_….sql`; app **Programs** | `table_q6_….csv`, `fig_q6_….png` |
| Q7 best value for field | MySQL §10 | `q7_….sql`; app **Programs** | `table_q7_….csv`, `fig_q7_….png` |
| EXPLAIN / EXPLAIN ANALYZE exports | MySQL §12 | `sql/04_index_experiments.sql` | `artifacts/query_plans/*_explain.{csv,txt}` |
| Experiment A (selectivity & column order) | MySQL §13 | `04_index_experiments.sql` | `table_performance_experiments.csv` rows A tight/loose |
| Experiment B (filter/order/top-N) | MySQL §14 | `04_index_experiments.sql` | same table, rows B; `fig_performance_comparison.png` |
| Result equivalence | MySQL §14 | notebook assert | `table_experiment_result_equivalence.csv` |
| Final index selection | docs | `sql/02_final_indexes.sql`, `docs/physical_design_summary.md` | app **Physical Design** page |
| Firestore subset load (10 institutions / 1,688 programs) | Firestore §15 | notebook §15 | `firebase_example_document.json` (`target_collection: institutions_demo`) |
| Firestore equality filter (AZ / public → 6 docs) | Firestore §15 | `src/firebase_db.query_institutions` | `state_ownership_results` in `firebase_example_document.json` |
| Firestore vs MySQL Q6 ranking match | Firestore §15 | `src/firebase_db.top_programs` | `table_firestore_q6_programs.csv` |
| Streamlit app live queries | — | `app/` pages | each page queries MySQL/Firestore live |
| Security (no committed credentials) | — | `.gitignore`, `.streamlit/secrets.example.toml` | repo contains placeholders only |
