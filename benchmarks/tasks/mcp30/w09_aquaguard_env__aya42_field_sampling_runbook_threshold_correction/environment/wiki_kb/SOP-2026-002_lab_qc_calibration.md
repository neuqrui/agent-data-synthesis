# SOP-2026-002: Lab QC & Calibration Procedures

**Version:** 2.1 (Active) | **Effective:** 2026-03-01 | **Owner:** Marta Kowalski (mkowalski@aquaguard.example)

## 1. Calibration Frequency
- ROE10 (LabCode 27): every 30 days or 50 samples, whichever first.
- PLM43 (ICP-MS, LabCode 1793): every 14 days.
- CL021 (phosphorus, LabCode 2333): every 21 days.
- Method 00048 (Ammonia Kone, LabCode 3116): every 28 days.

## 2. Acceptance Criteria
- Calibration curve R-squared >= 0.995.
- Blank spike recovery: 80-120% of target.
- Duplicate relative percent difference (RPD) <= 10% for mg/L, <= 20% for ug/L.

## 3. Out-of-Control Actions
- If R-squared < 0.995: re-calibrate, re-run last 5 samples.
- If RPD > threshold: flag in Airtable, open Jira LAB ticket.
- Two consecutive OOC: halt method, notify Lab Director within 2h.

## 4. Exception Clauses
- **E-1:** Field-deployable methods (pH, specific conductance) exempt from bench calibration; use field blanks.
- **E-2:** Emergency sampling (Tier 3 events) may skip duplicate requirement; document in Jira.
- **E-3:** USGS-N lab (LabCode 27) external QC overrides internal for ROE10.

## 5. Records Retention
- All calibration logs: 5 years minimum.
- Cross-reference LabID to Airtable `Lab Results Registry` within 48h of receipt.
