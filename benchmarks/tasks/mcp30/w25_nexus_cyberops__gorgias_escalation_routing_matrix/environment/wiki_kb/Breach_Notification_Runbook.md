# Breach Notification Runbook
Trigger: Confirmed SEV-1 data breach.

1. **T+0 min**: SOC on-call confirms scope. Open Jira SEV-1 ticket. Notify #incident-response Slack.
2. **T+15 min**: CISO briefed. Legal engaged. Preserve forensic evidence.
3. **T+1 hr**: Board notification (CSLS: 60% orgs have board cyber oversight).
4. **T+4 hrs**: Client notified via Gorgias + Gmail. Include scope, records, timeline.
5. **T+24 hrs**: Regulatory notification (ICO). BCP activated (73% charities / 69% businesses per CSLS).
6. **T+72 hrs**: Post-incident review. Update risk register. Supplier risk assessment (54% have standards per CSLS).

## Escalation Matrix
| Role | SEV-1 | SEV-2 | SEV-3 |
|------|-------|-------|-------|
| SOC Analyst | 15 min | 1 hr | 4 hrs |
| SOC Manager | 30 min | 2 hr | 8 hrs |
| CISO | 1 hr | 4 hr | 24 hrs |
| Board | 1 hr | 24 hrs | Quarterly |
