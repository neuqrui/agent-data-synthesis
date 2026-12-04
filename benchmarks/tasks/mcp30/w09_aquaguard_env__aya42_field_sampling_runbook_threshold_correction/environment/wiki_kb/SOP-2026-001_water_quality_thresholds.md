# SOP-2026-001: Water Quality Parameter Thresholds & Escalation

**Version:** 3.2 (Active) | **Effective:** 2026-01-01 | **Owner:** Jia Chen (jchen@aquaguard.example)

## 1. Numeric Thresholds (Tier Definitions)

| Parameter | Unit | Tier 1 (Watch) | Tier 2 (Alert) | Tier 3 (Critical) |
|-----------|------|----------------|----------------|-------------------|
| TDS (filtered) | mg/L | 35 | 45 | 60 |
| Specific Conductance | uS/cm | 900 | 1200 | 1500 |
| Selenium (Se) | ug/L | 3 | 5 | 10 |
| Manganese (ICP-MS) | ug/L | 30 | 50 | 100 |
| Ammonia (Kone) | mg/L | 0.01 | 0.05 | 0.10 |
| pH (lab, unfiltered) | - | 6.0-8.5 | 5.5-9.0 | <5.0 or >9.5 |
| ROE (diss. 180C) | mg/L | 40 | 50 | 75 |

## 2. Escalation Rules
- **Tier 1:** Log in Airtable `Lab Results Registry`, notify #lab-operations within 24h.
- **Tier 2:** Open Jira WQM ticket (priority High), notify #water-quality-alerts, email Lab Director within 4h.
- **Tier 3:** Immediate phone escalation to Lab Director + Regional FWS contact. File within 1h.

## 3. MRL/MDL Handling
- If `ValueQualifier` = `ltmdl` or `irl`, report as `<MRL` in FinalResult.
- If `LRL_MRLCode` = `lrl`, use MRL as reporting limit.
- Results below MDL are non-reportable; do NOT trigger escalation.

## 4. Exception / Exemption Clauses
- **E-1:** Stations in Togiak NWR (ARL08, GDN03, KNK02, MFG05, SAM21, TOK09) have a 10% seasonal buffer for TDS during snowmelt (May-Jul).
- **E-2:** USGS-N lab (LabCode 27) ROE10 results with MRL=MDL=10 are exempt from Tier 2 if FinalResult < 50 mg/L.
- **E-3:** Scottie Creek (SCT05) ammonia results < 0.010 mg/L are auto-closed; no Jira ticket required.
- **E-4:** Koyukuk/Kanuti basin stations (2011-2014 data) use the 203197.xlsx Parameters crosswalk; legacy codes map 1:1.

## 5. Approval Limits
- Tier 2 closure requires sign-off by Lab Director (mkowalski@aquaguard.example).
- Tier 3 closure requires Regional FWS + Lab Director dual sign-off.
- Exception waivers valid max 90 days, renewable once.
