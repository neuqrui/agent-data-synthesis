# Deliverable shape

Two files, both produced from the two ODS source files in `reference_files/`.

## 1. `Northumberland_ASC_per_capita_2025-26_review.xlsx`

Two sheets.

### Sheet `Reconciliation`
Documents the 2024-25 baseline verification (2025-26 file vs 2024-25 file). One row per geography checked, plus a full-screen summary row and annotation rows.

Required columns (row 4 header in the gold, but any header row is acceptable):
`geography_code`, `name`, `level`, `gce_2025_26_file`, `gce_2024_25_file`, `gce_match`, `pop_2025_26_file`, `pop_2024_25_file`, `pop_match`, `rate_2025_26_file`, `rate_2024_25_file`, `rate_match`, `note`.

Content that must be present:
- Spot-check rows for at least: **England**, **North East** (the in-scope region), **Northumberland** (subject), **Gateshead** (peer), and a handful of other authorities (the top and bottom of the ranking plus a couple in between).
- Each spot-check row carries the 2024-25 baseline value as read from the **2025-26 file** and as read from the **2024-25 file**, with a match flag. The two values agree for every geography (the baseline reconciles exactly).
- A **full-screen row** logging that the 2024-25 baseline reconciles for all **153** local authorities (e.g. "153/153").
- An **annotation row for Westmorland and Furness**: its 2023-24 columns are `[x]` (April-2023 merger, no full-year 2023-24 return) — a structural gap one year back — while its 2024-25 baseline is valid in both files, so it stays in the screen.
- An annotation for the **not-applicable marker convention change** (`[z]` in the 2024-25 file, `[n/a]` in the 2025-26 file).

### Sheet `Variance & Benchmark`
The per-capita growth screen for all **153** local authorities, ranked by `change_pct` descending. All 153 LA rows must be present (clearly-labelled England/region benchmark rows may be added, but the 153 LA rows are the substance).

Required columns:
`rank`, `geography_code`, `la_code`, `la_name`, `region`, `gce_2024_25`, `pop_2024_25`, `rate_2024_25`, `gce_2025_26`, `pop_2025_26`, `rate_2025_26`, `change_gbp`, `change_pct`, `gap_to_region_pct`, `gap_to_england_pct`, `recalc_rate_2024_25`, `recalc_rate_2025_26`.

Conventions:
- Rates in £ per 100,000 adults; GCE in £ thousands; population as headcount. Percentages to **one decimal place**; pounds as whole numbers.
- `change_gbp = rate_2025_26 − rate_2024_25`; `change_pct = change_gbp / rate_2024_25 × 100`.
- `gap_to_region_pct` / `gap_to_england_pct` = the authority's `change_pct` minus the region's / England's per-capita growth.
- `recalc_rate_2024_25` / `recalc_rate_2025_26` are **live formulas** `GCE / population × 100,000` that reproduce the published rate (to rounding).
- **Northumberland** and **Gateshead** rows highlighted.

Anchoring values (from Table 16, 2025-26 edition):
- Northumberland: rank 32; 68,576 → 76,216; change £7,640; +11.1%.
- Gateshead: rank 31; 78,132 → 86,947; +11.3%.
- Westmorland and Furness: rank 131; 75,801 → 78,071; change £2,270; +3.0% (kept in screen).
- Warrington rank 1 (top); Brent rank 153 (bottom).
- England 63,297 → 67,503 (+6.6%); North East 68,247 → 73,956 (+8.4%).

## 2. `Northumberland_ASC_per_capita_memo_2025-26.docx`

A short memo (roughly a page) with four sections, in order: **Findings**, **Drivers**, **Benchmark position**, **Recommendation**.

- **Findings** — Northumberland's per-capita rate and growth (+11.1%), its rank (32 of 153), and that the 2024-25 baseline was verified against the prior-year file (all 153 reconcile).
- **Drivers** — expenditure-led vs population-led, the Table 15 care-type split (long-term / short-term / other), and the England-level cash-vs-real (8% vs 4%) inflation context. No real-terms figure may be invented for an LA or region.
- **Benchmark position** — growth relative to Gateshead, the North East and England, and the level of the rate against those rails.
- **Recommendation** — a defensible read of what the growth implies and a concrete next action.

Numbers cited in the memo must tie to the workbook.
