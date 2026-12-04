**From:** s.whitfield@northumberland.gov.uk
**To:** finance.performance@northumberland.gov.uk
**Date:** Tue 10 Nov 2026
**Subject:** ASC per-capita screen for Thursday's performance panel

Hi,

The 2025-26 adult social care finance data tables landed on 22 October and I still haven't got round to them. The performance panel sits Thursday 12 November and the standing item is where we sit against the North East and England on per-capita adult social care spend, and what's driving the gap. I need it built properly — in a form Martin can audit cell by cell, not a chart.

The two source files are in the shared folder:

- `01-adult-social-care-finance-report-2025-2026-data-tables.ods` — the current edition
- `02-adult-social-care-finance-report-2024-to-2025-data-tables-13-nov.ods` — last year's edition, which we need to verify the 2024-25 baseline against

Table 16 in the current file (gross current expenditure per 100,000 adults, year-on-year comparison) is the heart of it. It carries both years' rates *and* the underlying gross current expenditure and ONS mid-year 18+ population, so you can recompute each rate as GCE ÷ population × 100,000 and check it against the published figure. Values are in £ thousands except the per-capita rate, which is in £. Report percentages to one decimal place and pounds as whole numbers.

I need two things back by end of day Wednesday 11 November:

**1. A workbook, `Northumberland_ASC_per_capita_2025-26_review.xlsx`, with two tabs.**

- **Reconciliation** — before anything is built on the 2024-25 baseline, verify it against the prior-year file. Spot-check England, the North East, us, Gateshead, and a handful of other authorities — at least the top and bottom of the ranking plus a couple in between. One row per geography, columns: `geography_code`, `name`, `level`, `gce_2025_26_file`, `gce_2024_25_file`, `gce_match`, `pop_2025_26_file`, `pop_2024_25_file`, `pop_match`, `rate_2025_26_file`, `rate_2024_25_file`, `rate_match`, `note`. Then run the check across **all 153 local authorities** and log the full-screen result as its own row — I want the honest count, whatever it is.
- **Variance & Benchmark** — the per-capita growth screen for all 153 local authorities, ranked by `change_pct` descending (rank on the precise value, not the rounded display figure — a couple of authorities sit within a tenth of a point of each other). Columns: `rank`, `geography_code`, `la_code`, `la_name`, `region`, `gce_2024_25`, `pop_2024_25`, `rate_2024_25`, `gce_2025_26`, `pop_2025_26`, `rate_2025_26`, `change_gbp`, `change_pct`, `gap_to_region_pct`, `gap_to_england_pct`, `recalc_rate_2024_25`, `recalc_rate_2025_26`. Put the recomputed rates in as live formulas (GCE ÷ population × 100,000) so Martin can see the check is real. Highlight our row and Gateshead's.

**2. A memo, `Northumberland_ASC_per_capita_memo_2025-26.docx`, four sections: Findings, Drivers, Benchmark position, Recommendation.** A page or so is enough. The recommendation is the bit I actually want to read — what our per-capita growth, relative to Gateshead, the North East and England, actually implies, and what we should do about it.

Three things that have bitten us before, so handle them deliberately:

- **Westmorland and Furness** shows `[x]` in the 2024-25 file's 2023-24 columns — April-2023 merger, no full-year 2023-24 return. That is a structural gap one year back, not a missing baseline for the year in scope. Look at what's actually in its 2024-25 and 2025-26 columns before deciding whether it belongs in the screen, and annotate whatever you do.
- The not-applicable marker changed convention between editions: `[z]` in the 2024-25 file, `[n/a]` in the 2025-26 file. Don't grep for only one.
- Table 4 (cash and real terms) is **England-only**, and for 2025-26 the real-terms value equals the cash value (deflator = 1), so the 8% cash vs 4% real gap is the inflation component. The LA and region per-capita rates in Table 16 are cash-only — do not invent a real-terms figure for us or any LA, it doesn't exist. If you want to explain the gap, Table 15 (long-term / short-term / other split) and Table 3 (finance type and income mix) are fair game.

Gateshead is the comparison council — same region, and the one we've used as the North East comparator in the last two reviews.

Send both files to me and Martin. And if the baseline doesn't reconcile, stop and come and see me before you build the screen — I'd rather hear it now than on Thursday.

— Sarah
