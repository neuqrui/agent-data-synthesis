# AI Security Incident Response SOP (v2.1 - ACTIVE)
**Owner:** ML Security Team | **Effective:** 2026-04-01 | **Review:** 2026-10-01

## Severity Tiers & Response Thresholds
| Tier | Trigger | SLA | Escalation |
|------|---------|-----|------------|
| 1 (Critical) | >5% error rate OR PII leak | 4 hours | CISO + CEO |
| 2 (High) | >1% error rate OR 3 anomalous predictions/hr | 8 hours | Head of ML Security |
| 3 (Medium) | Single anomalous prediction | 24 hours | On-call engineer |
| 4 (Low) | Theoretical / unconfirmed | 72 hours | Ticket queue |

## Procedure
1. **Detect**: Monitoring flags anomaly (threshold: 3 std-dev from baseline).
2. **Contain**: Isolate endpoint. Tier 1 → full rollback within 2h.
3. **Assess**: Classify vector (white-box / black-box per Queen's Belfast taxonomy).
4. **Remediate**: Deploy adversarial training patch or certifiable defence.
5. **Report**: Customer notification within SLA. Post-mortem within 5 business days.

## Exception / Exemption Clauses
- Sole traders on Starter tier (<£90k turnover, not VAT-registered): exempt from Tier 1 4h SLA; 24h applies.
- Research/sandbox environments: exempt from containment (step 2) but NOT reporting.
- Customers with <10 employees (LSBS 2023: 4.1m UK no-employee businesses): downgrade one tier.

## References
- Grant Thornton / MMU AI Risk Report (Mar 2024)
- DSIT AI Cyber Security Survey (Apr 2024): 47% no AI-specific practices
- Mindgard Recommendations (Feb 2024)
