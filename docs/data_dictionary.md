# Data Dictionary — final seven-table schema

Loaded from U.S. Department of Education College Scorecard **bulk CSV files**
(five annual `MERGED..._PP.csv` releases plus the two most-recent-cohort
files). The final notebook (`notebook/DSCI_551_Final_Project_Notebook.ipynb`,
section 3) produces the cleaned CSVs; `src/load_mysql.py` loads them. Table
definitions are the notebook export in `sql/01_create_schema.sql`.

## Suppression convention

The raw files mark suppressed values with `PS` / `PrivacySuppressed`; empty
strings, `NULL`, `NA`, and `N/A` also mean no data. The notebook converts all
of them to real NULLs before export — blank cells anywhere in the app or
tables mean "suppressed or not reported", never zero.

## `state` — 59 rows

59 geographic jurisdiction codes represented in the College Scorecard data:
**50 states + District of Columbia + 5 territories** (American Samoa, Guam,
Northern Mariana Islands, Puerto Rico, U.S. Virgin Islands) **+ 3 freely
associated states** (Federated States of Micronesia, Marshall Islands, Palau).

| Column | Type | Source | Description |
|---|---|---|---|
| `state_code` | CHAR(2), PK | `STABBR` | USPS / Scorecard jurisdiction code |
| `name` | VARCHAR(100) | notebook state-name map | Full jurisdiction name |

## `ownership` — 3 rows (notebook constant)

| Column | Type | Description |
|---|---|---|
| `ownership_id` | TINYINT, PK | 1 = Public, 2 = Private nonprofit, 3 = Private for-profit (source `CONTROL`) |
| `label` | VARCHAR(40) | Human-readable label |

## `institution` — 6,273 rows (most-recent cohorts file)

| Column | Type | Source column | Description |
|---|---|---|---|
| `unitid` | INT, PK | `UNITID` | IPEDS UNITID; natural key |
| `opeid` | VARCHAR(16) | `OPEID` | OPE ID (kept as text, leading zeros preserved) |
| `name` | VARCHAR(255) | `INSTNM` | Institution name |
| `city` | VARCHAR(120) | `CITY` | City |
| `state_code` | CHAR(2), FK | `STABBR` | → `state` |
| `zip` | VARCHAR(20) | `ZIP` | ZIP code |
| `latitude` / `longitude` | DECIMAL(10,7) | `LATITUDE` / `LONGITUDE` | Location |
| `ownership_id` | TINYINT, FK | `CONTROL` | → `ownership` (rows with other values dropped) |
| `locale` | SMALLINT | `LOCALE` | Locale code |
| `median_earnings_10yr` | DECIMAL(12,2) | `MD_EARN_WNE_P10` | Median earnings 10 years after entry |
| `median_earnings_6yr` | DECIMAL(12,2) | `MD_EARN_WNE_P6` | Median earnings 6 years after entry |
| `grad_debt_median` | DECIMAL(12,2) | `GRAD_DEBT_MDN` | Median debt of graduates |

## `institution_year` — 26,136 rows (one per institution × academic year)

Built from `MERGED2005_06`, `MERGED2010_11`, `MERGED2015_16`, `MERGED2019_20`,
`MERGED2022_23`; `academic_year` is the starting year taken from the filename.
Only rows whose `unitid` exists in `institution` are kept.

| Column | Type | Source column | Description |
|---|---|---|---|
| `unitid` + `academic_year` | INT + SMALLINT, composite PK | `UNITID` + file year | FK to `institution` |
| `enrollment` | INT | `UGDS` | Undergraduate enrollment |
| `admission_rate` | DECIMAL(7,6) | `ADM_RATE` | 0–1 (CHECK constraint) |
| `tuition_in_state` / `tuition_out_state` | DECIMAL(12,2) | `TUITIONFEE_IN` / `TUITIONFEE_OUT` | Published tuition & fees |
| `net_price` | DECIMAL(12,2) | `NPT4_PUB`, else `NPT4_PRIV` | Average net price (public first, private fallback) |
| `completion_rate_4yr` | DECIMAL(7,6) | `C150_4` | Completion within 150% of time, 0–1 (CHECK) |
| `retention_rate` | DECIMAL(7,6) | `RET_FT4` | Full-time first-year retention |

## `field` — 429 rows

| Column | Type | Source column | Description |
|---|---|---|---|
| `cip4` | CHAR(4), PK | `CIPCODE` (zero-padded to 4) | 4-digit CIP field code |
| `title` | VARCHAR(500) | `CIPDESC` | Field description |

## `credential_level` — 9 rows

| Column | Type | Source column | Description |
|---|---|---|---|
| `cred_level` | TINYINT, PK | `CREDLEV` | 1 = Certificate, 2 = Associate, 3 = Bachelor's, 4 = Post-bacc certificate, 5 = Master's, 6 = Doctoral, 7 = First professional |
| `label` | VARCHAR(120) | `CREDDESC` | Credential label |

## `program` — 216,684 rows (pooled field-of-study records)

| Column | Type | Source column | Description |
|---|---|---|---|
| `program_id` | BIGINT, PK, AUTO_INCREMENT | — | Surrogate key added by MySQL |
| `unitid` | INT, FK | `UNITID` | → `institution` |
| `cip4` | CHAR(4), FK | `CIPCODE` (zero-padded) | → `field` |
| `cred_level` | TINYINT, FK | `CREDLEV` | → `credential_level` |
| `graduates` | INT | `IPEDSCOUNT1` + `IPEDSCOUNT2` | Graduates count (NULL when both counts suppressed) |
| `median_debt` | DECIMAL(12,2) | `DEBT_ALL_STGP_ANY_MDN` | Median debt of completers |
| `earnings_count_1yr` | INT | `EARN_COUNT_WNE_1YR` | Number of graduates in the 1-yr earnings cohort |
| `median_earnings_1yr/4yr/5yr` | DECIMAL(12,2) | `EARN_MDN_1YR/4YR/5YR` | Median earnings N years after graduation |

Natural key: (`unitid`, `cip4`, `cred_level`) enforced by `uq_program_natural`.

## Final indexes

`sql/02_final_indexes.sql`: `idx_iy_year_admission` on
`institution_year(academic_year, admission_rate, unitid)` and
`idx_p_cred_cip_earnings` on
`program(cred_level, cip4, median_earnings_1yr DESC, unitid)` — the measured
winners of the notebook's experiments. Candidate designs that were measured
but not selected live in `sql/04_index_experiments.sql`.
