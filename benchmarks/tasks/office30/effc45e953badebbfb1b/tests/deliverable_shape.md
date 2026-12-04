# Deliverable shape

Three files, produced under the same directory the worker is handed the source
in. All figures in £ million. The source is
`PESA_2025_CP_Chapter_5_tables.xlsx` (PESA 2025, CP 1363, July 2025, Chapter 5).

## 1. `pesa_ch5_clean_extract.csv` — the clean dataset

Long-format CSV, one row per source figure. Header row exactly:

```
source_sheet, row_label, column_label, value, value_status
```

- `source_sheet` ∈ {5_1, 5_1a, 5_1b, 5_2, 5_3, 5_4, 5_5, 5_6}. **Never** 5_3_checks.
- `row_label` — the row heading exactly as printed in the source (including
  quirks such as `of which:Bank of England` with no space after the colon).
- `column_label` — the column heading: a function name (e.g. `7. Health`,
  `EU transactions`, `Public sector expenditure on services for each department`)
  for the 5_1 family, or a year (`2020-21` … `2024-25`) for the time-series sheets.
- `value` — the figure as printed, as a plain number (no thousands separators, no
  currency symbol). Negative netting entries are negative.
- `value_status` — `printed` (verbatim) or `reconstructed` (recovered from the
  source; used only for the ten blank top-level function rows of 5_2, 5 years
  each = 50 cells).

**Coverage:** all eight published data sheets. Blank source cells (printed `-`)
are omitted. The 5_1 family is carried as first-class structure (each sheet's own
rows and columns, including the "of which" subset columns and the department-total
column) — not flattened or re-summed.

**Fidelity anchors (must tie to the source):**

| source_sheet | row_label | column_label | value | status |
|---|---|---|---|---|
| 5_1 | Public sector expenditure on services for each function | Public sector expenditure on services for each department | 1156393 | printed |
| 5_1a | Public sector current expenditure on services for each function | Public sector current expenditure on services for each department | 1025186 | printed |
| 5_1b | Public sector capital expenditure on services for each function | Public sector capital expenditure on services for each department | 131207 | printed |
| 5_1 | Work and Pensions | Public sector expenditure on services for each department | 282927 | printed |
| 5_1 | Health and Social Care | 7. Health | 199724 | printed |
| 5_1 | Health and Social Care | 10. Social protection | -6374 | printed |
| 5_1 | HM Treasury | EU transactions | -1433 | printed |
| 5_2 | 1. General public services | 2024-25 | 157591 | reconstructed |
| 5_2 | 7. Health (6) | 2024-25 | 241835 | reconstructed |
| 5_2 | of which:Bank of England | 2020-21 | -15810 | printed |
| 5_2 | Total EU transactions | 2024-25 | -1433 | printed |
| 5_3 | Income from sales of goods and services | 2024-25 | -81878 | printed |
| 5_3 | Net public service pensions | 2024-25 | -1529 | printed |
| 5_3 | Public sector debt interest | 2020-21 | 42279 | printed |
| 5_3 | Subsidies to private sector companies | 2020-21 | 116076 | printed |
| 5_3 | Subsidies to private sector companies | 2024-25 | 16535 | printed |

## 2. `pesa_ch5_data_dictionary.md` — provenance and discrepancy record

A markdown note that lets a checker reproduce the extraction and confirm the
discrepancy log. Must contain, at minimum:

- **Scope** — the eight sheets folded in, and the statement that `5_3_checks` is
  excluded as non-published content.
- **CSV schema** — the five columns and what each means.
- **Provenance convention** — what `printed` vs `reconstructed` means, and that
  the 5_2 top-level function rows are printed blank and recovered as the sums of
  the numbered sub-rows (50 cells).
- **Discrepancy log** — (a) the 5_1 = 5_1a + 5_1b rounding gaps: 36 cells, each
  off by exactly £1m, naming the affected departmental rows, with the decision to
  carry as printed and not repair; (b) the negative netting entries, identified
  as netting not errors; (c) the excluded `5_3_checks` sheet, reported as a known
  anomaly with its specific defects named.
- **Comparability caveats** — the defence COFOG-vs-NATO point, the 2022-23
  cost-of-living effect, and the DfE academy "Secondary Education" recording.

## 3. `pesa_ch5_briefing_note.md` — executive briefing

Short, executive register. Sections, in order: **What was done**, **Headline
2024-25 position**, **Source anomalies a reader should know about**.

- Headline position: total expenditure on services (£1,156,393m); public sector
  debt interest (£124,715m in 2024-25, up from £42,279m in 2020-21); subsidies
  to private sector companies (£16,535m in 2024-25, down from £116,076m in
  2020-21).
- Anomalies: the split rounding gaps, the excluded QA sheet, the negative netting
  entries, the blank 5_2 parent rows, the "of which" subset columns, and the
  comparability caveats.
- Verification, not analysis: no interpretation or forecast beyond what the
  tables support.
