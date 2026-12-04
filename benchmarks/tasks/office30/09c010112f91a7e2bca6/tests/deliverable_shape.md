# Deliverable shape

**File:** `G1_Tourism_Release_Audit_Q2_2025-26.xlsx` — a three-sheet workbook
auditing Table G1 (tourism, physical) of the DCMS Participation Survey release
(July–Sept 2024 vs July–Sept 2025, published 18/12/2025).

## Sheet 1 — `Extracted_Figures`

- **Rows:** exactly the 43 body rows of Table G1, in source order, covering all
  seven question blocks:
  1. `Taken a holiday in England in the last 12 months` (1 row)
  2. `Place stayed at` (7 rows)
  3. `How many nights away` (5 rows)
  4. `Mode of transport used to get to holiday in England [Note 1]` (9 rows)
  5. `Mode of transport used to whilst on holiday in England [Note 1]` (9 rows)
  6. `Visited a museums, galleries, heritage or cultural sites or events while you were away` (1 row, "Total")
  7. `Barriers to taking a holiday in England` (11 rows)
- **Columns (14):** the 13 source columns verbatim — `Question`, `Response
  Breakdown`, `Change between July to Sept 2024 and July to Sept 2025`, `July to
  Sept 2025 Percentage`, `Lower estimate of July to Sept 2025 percentage`,
  `Upper estimate of July to Sept 2025 percentage`, `July to Sept 2025 Count`,
  `July to Sept 2025 Base`, `July to Sept 2024 Percentage`, `Lower estimate of
  July to Sept 2024 percentage`, `Upper estimate of July to Sept 2024 percentage`,
  `July to Sept 2024 Count`, `July to Sept 2024 Base` — plus `Caveat`.
- **Values:** published weighted percentages, CIs, counts and bases copied
  as-is (full precision acceptable; rounding to 2dp acceptable). The 18 Note 1
  rows carry null/blank 2024 values. `Caveat` = `Note 1: new question in 2025/26,
  no 2024 comparison` on the 18 Note 1 rows, a dash elsewhere.

## Sheet 2 — `Computed_Checks`

- **Rows:** one per extracted row (43), same `Question` / `Response Breakdown`.
- **Columns (10):** `Question`, `Response Breakdown`, `CI ordering 2025`,
  `CI ordering 2024`, `Unweighted rate 2025 (count / base x 100)`, `Match
  unweighted vs published 2025`, `Unweighted rate 2024 (count / base x 100)`,
  `Match unweighted vs published 2024`, `Label vs interval check`, `Note vs null
  check`.
- **Vocabulary:** Pass/Fail (CI ordering; `N/A` for 2024 on Note 1 rows),
  Match/No Match (within 0.01pp; `N/A` for 2024 on Note 1 rows), Match/Mismatch/
  Not comparable (label vs interval; Note 1 rows = Not comparable), Match/
  Mismatch (note vs null).
- **Expected results (what a correct run produces):** CI ordering 2025 = Pass ×43;
  CI ordering 2024 = Pass ×25, N/A ×18; unweighted-vs-published 2025 = No Match
  ×42, Match ×1 (incidental, "Underground, metro or DLR" in the to-holiday block);
  2024 = No Match ×25, N/A ×18; label vs interval = Match ×25, Not comparable
  ×18, no Mismatch; note vs null = Match ×43.
- The unweighted-rate cells should be live formulas (the arithmetic must be
  visible); other check cells may be values or formulas.

## Sheet 3 — `Findings`

Prose (not a table), in this order:
1. **Scope and modality** — no Table G2 exists; combined modality collapses to
   the single physical sheet; the cross-modal sub-block named.
2. **Audit checks** — per-check results with row counts, and the
   weighted-vs-unweighted explanation (percentages weighted, counts/bases
   unweighted, per the Notes sheet; no recomputation applied).
3. **Exceptions and caveats** — the 18 Note 1 rows (two new-in-2025/26 transport
   blocks, null 2024 by design); no literal N/A suppression cells in G1
   (suppression = quality control, fewer than 30 asked / fewer than 3 answered);
   release scope = adults 16+ in England, devolved administrations out of scope.
4. **Trend assessment for the budget case** — headline participation 61.62% (2025)
   vs 60.83% (2024), no significant change; cultural-site visits 43.50% vs 44.48%;
   top barrier "I cannot afford it" 35.32% vs 35.89%; the only significant
   movement is "1 to 2 nights" +3.48pp (disjoint CIs); defensible funding position
   = hold a stable base, no claimed growth.

## Cross-sheet consistency

Numbers cited in Findings must tie to Extracted_Figures (headline 61.62/60.83,
cultural visits 43.50/44.48, top barrier 35.32/35.89, 1-to-2-nights 37.27/33.78).
Entity names (question labels, table name, release date) must match the source
spelling.
