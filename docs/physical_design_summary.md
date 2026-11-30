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

**Experiment A — `a2_year_admission` (+0.375 MB).** Both `a1` and `a2` were
used by the optimizer; the difference is how much of the index each one has to
walk. In the loose condition, `a1` (leading `admission_rate`) ran a covering
range scan over `admission_rate < 0.80` that touched **~6,105 index entries**
across *all* academic years, applying the `academic_year = 2022` filter only
after the scan. `a2` seeks `academic_year = 2022` **inside** the index first
and then applies the same admission-rate range, touching **~1,005 entries** —
about 6× fewer, which is exactly why it won: 13.54 ms vs 42.46 ms baseline
(**3.1×**) loose and 3.63 ms vs 13.71 ms (**3.8×**) tight. `a3`
(`admission_rate` leading) loses for the same reason `a1` does: a leading
range column prevents seeking directly on the equality column.

**Experiment B — `b2_reversed_column_order` (+6.5 MB over structural).** What
actually removes the sort is **including `median_earnings_1yr DESC` (and
`unitid`) in the index**. `b1` (`cip4`, `cred_level` only) finds the ~1,159
matching rows via `idx_p_cip_cred` but then needs an explicit
`Sort: median_earnings_1yr DESC` node (5.46 ms in the saved plan). `b2` and
`b3` produce **structurally identical plans** — an ordered index range scan
with an index condition and no Sort node, returning the first 20 rows
immediately (~0.72 ms in both plans) — because `cred_level` and `cip4` are
*both* equality predicates, so either column order is fully seekable. The
benchmark medians favored `b2` (2.96 ms) over `b3` (3.94 ms), but with
equivalent plans that margin is run-to-run variance, not optimizer proof that
`(cred_level, cip4)` ordering is inherently superior. We keep `b2` as the
measured winner; the decisive design choice is adding the earnings column
(14× vs the 42.36 ms structural baseline), not the order of the two equality
columns.

## Interpretation notes

- **When the optimizer skips an index:** for very low-selectivity ranges
  (e.g. `admission_rate < 0.80` on its own) MySQL still used `a1`, but the
  covering scan read ~6× more index entries than necessary; the composite
  `a2` avoided that trade-off by seeking on the equality column first.
- **Sort elimination:** only the designs that store `median_earnings_1yr DESC`
  removed the explicit Sort node (see `b1` vs `b2`/`b3` plans under
  artifacts/query_plans/).
- **Correctness:** all 12 designs returned identical result sets (single
  distinct `result_hash` per experiment/condition), so the speedups were
  correctness-neutral.
- **Limitation:** timings are warm-cache medians on a single-machine
  instance; absolute numbers will differ under load. The `a2` scan-width
  advantage is structural, while the `b2`-over-`b3` margin should be treated
  as noise.

_Last updated: 2026-11-30 from the final notebook run (2026-11-30 UTC),
plan excerpts under artifacts/query_plans/._
