# Billing Operations SOP (v1.0 - ACTIVE)
**Effective:** 2026-01-01 | **Owner:** Sarah Chen (MD) | **Review:** Quarterly

## Monthly Portfolio Management Fee
- Formula: Monthly Fee (GBP) = Client AUM (in GBP bn) x 85
- Applies to all engagements with stage IN ('active', 'in_progress')
- Billed on the 1st of each month for the current month
- Example: Client with AUM of 120.0 bn GBP -> monthly fee = 120.0 x 85 = 10,200.00 GBP

## Proration Rules
- If engagement close_date is strictly after the last day of the billing month (e.g., > 2026-11-30 for November): full fee applies
- If engagement close_date falls within the billing month (after the 1st, on or before the last day, e.g., 2026-11-02 to 2026-11-30): apply 50% proration factor to the full fee
- If engagement close_date is on or before the 1st of the billing month (e.g., <= 2026-11-01): no invoice generated for that month
- If engagement stage is NOT in ('active', 'in_progress'): no invoice generated regardless of close date

## Invoice Numbering
- Format: FB-YYYY-MMXX where XX is sequential within the month
- For November 2026 recurring batch: start at FB-2026-1109 (existing invoices use 1101-1108)
- Doc number prefix: FB-2026-11

## Notification Requirements
- Prorated invoices: send Gmail to the client email explaining the 50% reduction, the engagement close date, and the prorated amount
- Full invoices: no individual notification required (batch processing)
- Use the client email from the ERP clients table

## Approval
- Monthly recurring invoices < 50k GBP: auto-approved (Billing Ops)
- Monthly recurring invoices 50k-100k GBP: MD approval required
- Monthly recurring invoices > 100k GBP: MD + Compliance sign-off
