# SOP: Annual Steel Data Return to DBT (ACTIVE)
**Owner:** Compliance Manager | **Review Cycle:** Annual | **Last Updated:** 2026-07-20

## Process
1. **Collect** EN10204 Type 3.1 certificates from all steel suppliers (deadline: 4 weeks before FY end).
2. **Validate** each record against the 7 product categories. Confirm tonnage, origin country, melted-and-poured flag.
3. **CDN Check** – For any project ≥£10m or >500t, verify CDN confirmation reference exists.
4. **Consolidate** by parent department using the PPN 022 Actuals Data Template (xlsx).
5. **Submit** to DBT within **10 weeks** of financial year end (31 March). FY2026/27 deadline: **14 June 2027**.
6. **Archive** signed certificates and CDN references in the ERP compliance_records table.

## Approval Limits
| Value | Approver |
|-------|----------|
| < £1,000,000 | Procurement Analyst |
| £1,000,000 – £10,000,000 | Head of Procurement |
| > £10,000,000 | Head of Procurement + Legal (CDN mandatory) |

## Exceptions
- National security exemption (Sch 2 para 25): document justification, Legal sign-off required.
- Supplier unable to provide EN10204 3.1: contract MUST be voided or re-sourced (see SSAB case, Jul 2026).
- Projects < £10m AND < 500t: CDN not required but data return still mandatory.

## Reconciliation Tolerance (Effective 2026-07-23)
When reconciling QuickBooks estimates against ERP steel orders for month-end close:
- Any variance in **tonnage** or **unit value** exceeding **±5%** must be flagged as a discrepancy and corrected.
- Coverage gaps (pending orders with no corresponding estimate line) and phantom lines (estimate lines with no corresponding pending order) must be resolved before close.
- All corrections must be documented in `deliveries/reconciliation_matrix.csv`.
- ERP order status must be updated to `estimated` once the corrected estimate is created.
- Audit trail entries are mandatory for each status change.
