# MSIF 2026-27 Budget Planning SOP (INTERNAL)
**Effective:** 2026-11-01 | **Owner:** Finance & MSIF Reporting | **Classification:** Internal

## 1. Scope
This SOP governs the internal budget load of 2026-27 provisional MSIF fee rates into the ERP budget module.

## 2. Threshold & Justification Requirements
- **Uplift justification threshold:** Any single service line with a year-on-year uplift **exceeding 8%** (strictly greater than 8.0%) requires a mandatory justification paragraph in the Confluence page "MSIF 2026-27 Budget Planning" (space: Finance).
- The justification must cite the specific 2025-26 final rate, the 2026-27 provisional rate, and the computed percentage delta.
- Service lines at or below 8.0% are loaded silently with no justification required.
- **Note:** This 8% internal threshold is distinct from the 5% DHSC approval cap in the MSIF Fee Reporting SOP 2025-26.

## 3. Data Source Rules
- 2025-26 rates: Use the **FINAL** column from `msif-final-reporting-template-2025-to-2026-updated-22-april-2026.xlsx` (sheet "Fee rates (2025 to 2026)").
- 2026-27 rates: Use the **PROVISIONAL** column from `msif-provider-fee-reporting-2026-to-2027-local-authority-data-tables.xlsx` (sheet "Fee rates (2026 to 2027)").
- **NEVER** mix provisional 2025-26 figures with final 2025-26 figures, or use the "UNVERIFIED" / "DO NOT USE" sheets.

## 4. ERP Load
- Target table: `FY2026-27 – MSIF Provisional`
- Columns: `service_line`, `rate_2025_26_final`, `rate_2026_27_provisional`, `uplift_pct`, `justification_required` (TRUE/FALSE)
- Deliver a CSV summary to `deliveries/msif_2026_27_budget_load.csv`

## 5. Confluence Output
- Page title: "MSIF 2026-27 Budget Planning"
- Space: "Finance"
- Body must include a justification paragraph for each service line exceeding the 8% threshold.
