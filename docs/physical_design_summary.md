# Selected final design (Physical Design page)

Updated by the team after each experiment rerun — the Physical Design page
renders this file verbatim.

## Selected indexes

| Index | Table | Definition | Source design |
|---|---|---|---|
| `idx_iy_year_admission` | `institution_year` | (`academic_year`, `admission_rate`, `unitid`) | Experiment A, design `a2_year_admission` |
| `idx_p_cred_cip_earnings` | `program` | (`cred_level`, `cip4`, `median_earnings_1yr` DESC, `unitid`) | Experiment B, design `b2_reversed_column_order` |

Structural FK indexes (`idx_program_fk_cip4`, `idx_program_fk_cred_level`)
remain from `01_create_schema.sql`. Everything lives in
`sql/02_final_indexes.sql`; rejected candidates stay in `04_index_experiments.sql`.

## Why these two

**Experiment A — `a2_year_admission` (+0.375 MB).** `academic_year` is an
equality predicate and `admission_rate` a range, so leading with the equality
column gives the optimizer a usable range on the second column. It won the
loose-selectivity condition (13.54 ms vs 42.46 ms baseline, **3.1×**) and tied
the best tight-selectivity time (3.63 ms vs 13.71 ms, **3.8×**). `a1`
(admission-rate only) matched a2 when tight but was 18% slower when loose;
`a3` (reversed column order) lost to a2 under both conditions because the
leading range prevents direct seeking on `academic_year`.

**Experiment B — `b2_reversed_column_order` (+6.5 MB over structural).**
`cred_level = 3` is the equality, `cip4` narrows further, and storing
`median_earnings_1yr DESC` in the index removed the explicit sort for the
top-20 retrieval: 2.96 ms vs 42.36 ms baseline (**14×**), versus 6.47 ms for
the two-column `b1`. `b3` (same columns as b2 but `cip4` leading) was 33%
slower (3.94 ms) and no smaller — the equality-first order wins. The plan
excerpt (`experiment_b_b2_reversed_column_order_explain_analyze.txt`) shows an
index range scan with no Sort node.

## Interpretation notes

- MySQL ignored `a1` in the loose condition: a range on `admission_rate < 0.80`
  touches ~most of the table, so a full scan/other index was cheaper than
  random row lookups; the composite a2 avoided that trade-off.
- All 12 designs returned identical result sets (single distinct `result_hash`
  per experiment/condition), so speedups were correctness-neutral.
- Limitation: timings are warm-cache medians on a single-machine instance;
  absolute numbers will differ under load, though the ordering held across
  both selectivity conditions.

_Last updated: 2026-11-29 from the final notebook run (2026-11-30 UTC)._
