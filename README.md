# College Scorecard Database — DSCI 551 Final Project

Olivia Liau & Selena Wang. This repository turns U.S. Department of Education
[College Scorecard](https://collegescorecard.ed.gov/data) **bulk CSV files**
into a seven-table MySQL database, benchmarks index designs with
`EXPLAIN` / `EXPLAIN ANALYZE`, mirrors a small denormalized demo subset into
Firebase Firestore, and serves everything through a Streamlit app with live
queries.

Data acquisition uses the Department's official **bulk-file downloads** (the
same ZIPs from the Scorecard data page) — no live API calls anywhere in the
project.

## Architecture

```
Official bulk ZIPs (Google Drive, 01_raw_data/)        [never committed]
        |  final notebook §2-3 (checksums, cleaning, suppressed -> NULL)
        v
Cleaned CSVs (02_cleaned_data/ on Drive, data/cleaned/ locally)   [never committed]
        |
        +--> MySQL 8 "college_scorecard" (7 tables)  <- python -m src.load_mysql
        |        ^ live queries: app/pages (Explorer, Trends, Programs)
        |        ^ workload SQL: sql/ + src/queries.py
        +--> Firestore "institutions_demo" (10 institutions, 1,688 programs)
        |        ^ live queries: app/pages/4_Firestore_Demo.py
        +--> notebook evidence -> artifacts/ (figures, tables, plans, metadata)
                 ^ Physical Design page reads these as PRECOMPUTED evidence only
```

`notebook/DSCI_551_Final_Project_Notebook.ipynb` is the single source of
truth: it reproduces the entire pipeline — raw download + checksums, cleaning,
the seven-table MySQL build, the workload queries, both physical-design
experiments, and the Firestore demo load (section 15, collection
`institutions_demo`). Its executed outputs are kept as evidence — do not
rewrite notebook results.

## The seven-table schema

| Table | Rows (final run) | Grain |
|---|---|---|
| `state` | 59 | geographic jurisdiction lookup — 50 states, DC, 5 territories, 3 freely associated states |
| `ownership` | 3 | ownership lookup (1 Public / 2 Private nonprofit / 3 Private for-profit) |
| `institution` | 6,273 | one row per institution (most-recent cohorts) |
| `institution_year` | 26,136 | institution × academic year (2005, 2010, 2015, 2019, 2022) |
| `field` | 429 | 4-digit CIP field lookup |
| `credential_level` | 9 | credential lookup |
| `program` | 216,684 | pooled field-of-study records |

Full column reference with source-file mappings: `docs/data_dictionary.md`.
DDL: `sql/01_create_schema.sql` (notebook export preserved under
`sql/notebook_generated/`).

## Prerequisites

- Python 3.11+
- MySQL 8.0+ running locally (`CHECK` constraints need 8.0.16+, `EXPLAIN ANALYZE` 8.0.18+)
- A Firebase project with a **default Firestore database** (only for the demo page)
- The team's Google Drive folder `DSCI551_Final_Project/` with `01_raw_data/`
  and `02_cleaned_data/`

## Local setup

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .streamlit/secrets.example.toml .streamlit/secrets.toml   # then fill in values
```

## MySQL setup and loading

1. Put the seven cleaned CSVs in `data/cleaned/` (copy `02_cleaned_data/` from
   the shared Drive): `state.csv`, `ownership.csv`, `institution.csv`,
   `institution_year.csv`, `field.csv`, `credential_level.csv`, `program.csv`.
2. Create and load (idempotent — empty tables are filled, populated ones are
   skipped):

   ```bash
   python -m src.load_mysql
   ```

   To **drop and rebuild** the whole database from scratch, add the explicit
   destructive flag:

   ```bash
   python -m src.load_mysql --rebuild
   ```

3. Optional checks: `mysql -u <user> -p college_scorecard < sql/03_integrity_checks.sql`

Final production indexes (`sql/02_final_indexes.sql`) are applied
automatically by the loader; the measured-but-rejected candidates live only in
`sql/04_index_experiments.sql` and are never applied by the app.

## Firebase setup

Choose one of three credential sources (checked in this order):

1. **Inline service account** (preferred for Streamlit deployment): paste the
   JSON body into `.streamlit/secrets.toml` under `[firebase.service_account]`.
   Keep the `\n` escapes in `private_key` — the app normalizes them safely.
2. **Service-account file**: set `service_account_path` under `[firebase]`, or
   the `FIREBASE_SERVICE_ACCOUNT` environment variable.
3. **Application-default credentials**: set `GOOGLE_APPLICATION_CREDENTIALS`.

The demo page queries collection `institutions_demo` — **the 10-institution
demo subset loaded by the Firestore notebook, not the full dataset**. Under
default single-field automatic indexing no composite index is required; if
Firestore reports a missing index, create the suggested index in Firebase
console → Firestore → Indexes and reload (the app shows the exact message).

## Run Streamlit

```bash
streamlit run app/streamlit_app.py
```

Pages: **Overview** (schema, live row counts, ER diagram, connection status) ·
**Institution Explorer** (live Q3-equivalent filters) · **Trends** (live Q1,
Q2, Q4) · **Programs** (live Q6, Q7) · **Firestore Demo** (live Firestore) ·
**Physical Design** (precomputed notebook evidence — the only page that reads
`artifacts/`; no DDL is executed by the app).

If MySQL or Firestore is unreachable, pages show a friendly setup message
instead of crashing.

## Expected folder structure

```
app/                    Streamlit app (entry + 5 pages, ui helpers)
artifacts/
  figures/              ER diagram, q1-q7 figures, missingness/coverage/performance
  results/              exported CSV tables (workload results, experiments, …)
  query_plans/          EXPLAIN + EXPLAIN ANALYZE exports per design
  metadata/             manifests, query parameters, environment info
data/cleaned/           seven cleaned CSVs (from Drive; gitignored)
docs/                   data dictionary, evidence map, demo script, design summary
notebook/               the final notebook (MySQL pipeline + Firestore demo, executed outputs kept)
sql/                    01 schema · 02 final indexes · 03 integrity · 04 experiments
                        notebook_generated/ = the notebook's own SQL export
src/                    config · mysql_db · queries · firebase_db · artifacts · load_mysql
tests/                  pytest suite (no live database required)
```

Artifact paths are resolved centrally (`src/artifacts.py`), so the numbered
Drive-folder names (`06_report_figures/`, `09_results_tables/`, …) also work
if the evidence is pasted that way. Required for the **Physical Design** page:
`table_performance_experiments.csv` (+ ideally the plan texts and performance
figure). Everything else in `artifacts/` is optional; missing files produce an
informative message, never a crash. The ER diagram on the Overview page needs
`fig_er_diagram.png`.

## Security

- Credentials live only in `.streamlit/secrets.toml` or environment variables;
  `.gitignore` blocks `.env`, `.streamlit/secrets.toml`, and
  `*serviceAccount*.json`.
- Raw and cleaned data never enter Git — share via the Drive folder.
- If a credential ever leaks, rotate it (Firebase: delete the service-account
  key in console; MySQL: `ALTER USER ...`).

## Demo walkthrough

`docs/demo_script.md` gives a six-step presentation order (schema → live MySQL
filter → live program query → physical-design evidence → live Firestore →
MySQL-vs-Firestore wrap-up). `docs/report_evidence.md` maps every rubric item
to its notebook section, SQL file, and exported artifact.

## Reproducibility

- The notebooks are the source of truth: raw-file SHA-256 checksums
  (`raw_file_manifest.csv`), query parameters (`query_parameters.json`), and
  the artifact manifest are exported under `artifacts/metadata/`.
- Loading is deterministic: same cleaned CSVs + `sql/01_create_schema.sql` +
  `python -m src.load_mysql` rebuild the identical database; `--rebuild`
  guarantees a from-scratch run.
- Index experiments export per-design plans and 10-repetition timings with a
  result-hash equality check, so any rerun can be compared against the saved
  evidence.
- Tests: `pytest` — covers query functions (SQLite fixtures), parameter
  binding, missing-credentials behavior, artifact validation, Firestore
  document transforms, and loader idempotency. No live database needed.
