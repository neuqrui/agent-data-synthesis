# HR-SAL-2026: Salary Benchmarking Policy (ACTIVE)

**Version:** 3.2 | **Effective:** 2026-01-01 | **Owner:** VP People Ops

## Scope
Applies to all US-based full-time and contractor offers.

## Market Data Sources
- Primary: BLS OES 2024 (Maryland: 2,746,300 employed, $36.60/hr mean, $76,130 annual mean)
- Secondary: Connecticut OES 2024 (1,631,510 employed, $25.76/hr mean, $53,560 annual mean)
- UK SME reference: LSBS 2023 Cohort B (4.1m businesses without employees; ~70% not VAT-registered)

## Tier Definitions
| Tier | Annual Range (MD) | Annual Range (CT) | Approval |
|------|-------------------|-------------------|----------|
| T1 - Entry | $35,680 - $58,050 | $33,617 - $53,560 | Hiring Manager |
| T2 - Mid | $58,050 - $96,050 | $53,560 - $90,435 | HR Director |
| T3 - Senior | $96,050 - $142,600 | $90,435 - $130,765 | VP People Ops |
| T4 - Exec | >$142,600 | >$130,765 | CTO + CFO |

## Numeric Thresholds
- Minimum offer: 25th percentile of target SOC in target LWDA
- Maximum offer without exception: 75th percentile
- Exception above 75th: requires written justification + 2 approvers
- Suppression markers ('C', 'N/A', '>115.00') in source data MUST be excluded from percentile calculations
- 3,829 rows / 748 SOC codes in CT dataset; 6,814 rows in MD dataset

## Exception / Exemption Clauses
1. Candidates with 5+ years in niche SOC (e.g., 13-1141 HR Managers) may receive up to 90th percentile with VP approval.
2. Contractors engaged <90 days are exempt from T3/T4 approval (capped at $46.18/hr MD experienced rate).
3. International contractors: if entity is not VAT-registered (per LSBS 2023, ~70% of UK sole traders), apply 15% gross-up to base rate.
4. Offers below 10th percentile are auto-voided (see ENV-003 incident 2026-06-09).

## Review Cycle
Quarterly. Next review: 2026-09-15.
