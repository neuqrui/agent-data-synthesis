# IFRS 17 Quarterly Re-measurement Runbook

## Trigger
Quarter-end (Mar/Jun/Sep/Dec) or material event (cat loss > 2M GBP).

## Steps
1. Extract open contracts from ERP (table: policies) where status = active
2. Apply discount rate 4.8% (verify against FReM 2025 schedule)
3. Calculate risk adjustment per line: fleet 3.8%, construction 4.2%, technology 3.0%
4. Exclude indemnities to suppliers (IFRS 17 para B11)
5. Contracts > 12 months: BAA; else PAA
6. Post to QuickBooks: Claims Payable (qb-a02), Reinsurance Recoverable (qb-a03)
7. Notify Underwriting Committee if total adjustment > 1,000,000 GBP
8. File in Salesforce: create Note on affected opportunities

## Validation
- Total BAA + PAA must equal sum of individual contract measurements
- Reinsurance recoverable must not exceed treaty attachment (5,000,000 GBP)
- Cross-check against Companies Register compliance data (SIC breakdown)
