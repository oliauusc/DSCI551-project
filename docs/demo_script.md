# Demo script (order + talking points)

A short, reliable demonstration order. Every step uses a live database except
step 4, which uses the notebook's exported evidence (labeled as such in the app).

1. **Overview & schema** (`app/streamlit_app.py`, first page)
   - Show the seven-table schema summary, the ER diagram, and the live row
     counts (state 59, ownership 3, institution 6,273, institution_year
     26,136, field 429, credential_level 9, program 216,684).
   - Point out the connection badges: MySQL = primary complete database;
     Firestore = demo subset only (10 institutions / 1,688 programs).
2. **Live MySQL institution filter** (*Institution Explorer* page)
   - Set year 2022, max admission 0.30, min earnings 50,000 (Q3 defaults);
     add state `CA` and ownership "Private nonprofit" live.
   - Mention: every value is a bound parameter; result limit is enforced.
3. **Live program query** (*Programs* page)
   - Search "Arizona State", pick ASU Campus Immersion (UNITID 104151) — same
     school as the notebook's Q6. Then choose "Business Administration, General.
     (5202)" with ≥ 20 graduates for Q7.
   - Note blank cells = suppressed values, excluded earnings rows.
4. **Physical-design comparison** (*Physical Design* page)
   - Show the validated 12-row experiment table (8 for A, 4 for B), the
     result-equivalence check, then compare plans: loose a0 baseline vs
     a2_year_admission; b0 vs b2 (sort eliminated).
   - Land on the selected final design (02_final_indexes.sql) with its
     speedups (A: 3.1–3.8×; B: 14×) and storage costs.
5. **Live Firestore demo** (*Firestore Demo* page)
   - Look up UNITID 104151 directly; run the state/ownership peer filter
     (AZ + Public → 6 documents); rank ASU's programs by `median_earnings_1yr`
     (matches MySQL Q6's top 25).
   - Emphasize the visible subset warning and the denormalized
     `title`/`credential` copies.
6. **MySQL vs Firestore wrap-up**
   - MySQL: full dataset, joins, aggregates, physical-design control.
   - Firestore: single-fetch profile documents and simple ranked reads, at
     the cost of duplicated labels and no joins; only the demo subset exists.
