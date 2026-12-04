# Trade Compliance SOP (Active – v2.1, 2026-05-15)
## Purpose
Govern export/import classification for semiconductor goods & services per DCMS Sectors Economic Estimates 2021.
## Numeric Thresholds
- Single-transaction export **> £10M**: dual-use screening (SIC 26 codes).
- Annual aggregate trade per sub-sector **> £100M**: quarterly DCMS reconciliation.
- Suppressed cells (`c`): must NOT enter financial models; use `x` (not published) or `r` (revised).
## Procedure
1. Classify commodity code (HS 8542 ICs, 8541 diodes).
2. Check EU-Exit / COVID caveats in DCMS notes worksheet.
3. Creative Industries / Cultural Sector: apply services table (export £1.8bn, import £0.9bn).
4. Log in ERP `audit_log` with `action='trade_classify'`.
## Exception
- Intra-group transfers between Orion fabs (NE, HLR, NW, Yorks, Midlands) exempt from dual-use if ≤ £5M.
