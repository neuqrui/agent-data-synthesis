# Deliverable shape

Four files, produced in the same folder, named exactly as below. All values derive from `summed-monthly-23.ods` (the May 2024 DCMS Economic Estimates provisional annual release). No monthly data is used.

## 1. `dcms_sic_reference.csv`

Cleaned sector → subsector → SIC07 reference table.

- **Columns (exact):** `sector`, `subsector`, `sic07_code`, `sic07_description`, `shared_with_other_sector`, `notes`
- **Rows:** 52 — one row per (sector, subsector, SIC07 code) tuple from the source's Table 1b (51 mapping rows) plus one Civil Society row.
- **Subsector names** as published in Table 1b (e.g. `Film, TV, video, radio and photography` for Creative Industries, `Film, TV and Music` for the Cultural Sector).
- **`shared_with_other_sector`:** `yes` for any SIC code that appears under **both** Creative Industries and the Cultural Sector in Table 1b, `no` otherwise. Shared codes keep one row per sector — they are never collapsed into a single row.
- **Civil Society row:** `sector` = `Civil Society`, empty `subsector` and `sic07_code`, `shared_with_other_sector` = `no`, and a `notes` entry stating the sector is not defined by SIC codes / not decomposable at SIC level (NPISH methodology, source note 5).
- **SIC 4763** (a retail code, "Retail sale of music and video recordings in specialised stores") stays under the Cultural Sector as published, with a `notes` flag that it is a retail code carried forward as published.
- No row, column, or value may contain the source's authoring residue `Crafts2`.

## 2. `dcms_annual_gva.csv`

Normalized annual GVA series, 2022 chained volume prices, £m.

- **Columns (exact):** `series`, `type`, `parent_sector`, `gva_2019`, `gva_2020`, `gva_2021`, `gva_2022`, `gva_2023_r`
- **Rows:** 25 — the seven headline series from the source's Table 2 with `type` = `sector` and empty `parent_sector` (Civil Society, Creative Industries, Cultural Sector, Gambling, Sport, All DCMS excl Tourism, UK), then the eighteen subsectors with `type` = `subsector` and `parent_sector` = `Creative Industries` or `Cultural Sector`.
- **Values:** the source's published Table 2 figures, unmodified (no corrections, no re-rounding). The 2023 column is named `gva_2023_r` to carry the source's `[r]` provisional/revised flag.
- The source's `All DCMS (excl Tourism)  [note 9]` header becomes the series name `All DCMS (excl Tourism)` (no note marker).
- The source's Cultural Sector column `Crafts2` is renamed `Crafts`; it is distinguished from the Creative Industries `Crafts` row by `parent_sector`. Both Crafts rows carry the same values.
- No value or name may contain `Crafts2`.

## 3. `dcms_metrics.csv`

Derived metrics, one row per citable series.

- **Columns (exact):** `series`, `parent_sector`, `cagr_2019_2023_pct`, `change_2020_vs_2019_pct`, `change_2023_vs_2022_pct`, `share_of_all_dcms_2023_pct`, `share_of_uk_2023_pct`
- **Rows:** 24 — the six headline series (the five named sectors plus `All DCMS (excl Tourism)`; UK is excluded, it is a denominator only, with empty `parent_sector`) plus the eighteen subsectors with `parent_sector` set.
- **Formulas:**
  - `cagr_2019_2023_pct` = `(gva_2023_r / gva_2019)^(1/4) − 1`, in percent
  - `change_2020_vs_2019_pct` = `gva_2020 / gva_2019 − 1`, in percent
  - `change_2023_vs_2022_pct` = `gva_2023_r / gva_2022 − 1`, in percent
  - `share_of_all_dcms_2023_pct` = `gva_2023_r / All DCMS (excl Tourism) gva_2023_r × 100`
  - `share_of_uk_2023_pct` = `gva_2023_r / UK gva_2023_r × 100`
- **Precision:** all percentages rounded to one decimal place.

## 4. `dcms_comparability_notes.md`

Data-quality / comparability note set for non-specialist readers (fund teams, client-facing analysts). Plain language, short sections. Must cover, at minimum:

1. **Price basis** — levels in 2022 chained volume prices; not directly comparable to the pre-November 2023 vintages published in 2019 prices; growth rates unaffected.
2. **Coverage** — Tourism excluded from the release.
3. **Data status** — 2023 is a provisional revised estimate (`[r]`), subject to further revision.
4. **Sector overlap** — All DCMS total is lower than the sum of the individual sectors because sectors share SIC codes; shares are not additive; the 2023 overlap amount (sum of the five named sectors minus the All DCMS total) is stated.
5. **Rounding and tie-out** — the per-year residuals (subsector sum minus sector total, £m) for Creative Industries and the Cultural Sector are documented and framed as expected rounding/overlap artifacts, not errors; published totals are retained unmodified.
6. **Civil Society** — NPISH-based estimation, not decomposable at SIC level.
7. **Data-quality flags** — SIC 4763 (retail code) mapped under the Cultural Sector, carried forward as published; the `Crafts2` → `Crafts` rename documented.

The notes must not present any residual or overlap gap as a data error, and must not imply that published figures were corrected.
