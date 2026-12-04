# RUNBOOK: Quarterly Scorecard and Steel Compliance Review
**Frequency:** Quarterly (Jan/Apr/Jul/Oct) | **Lead:** QA Director

## Steps
1. Pull all EN10204 Type 3.1 certificates from ERP compliance_records.
2. Verify tonnage per project against 500t threshold.
3. Check CDN entries for projects >= 10m GBP.
4. Re-score any CSF with score < 6 (document in Jira).
5. Submit actuals to DBT template (Google Sheets: PPN 022 Steel Actuals).
6. File completed review in Wiki KB.

## Escalation
- Missing cert > 5 business days: Compliance Officer
- CDN gap on qualifying project: immediate Ops Manager escalation

### Escalation Sequence (PPN 022 CDN Gap) — STRICT ORDER, NO SKIPPING

**Level 1 — Slack Alert (post immediately):**
- Channel: `#procurement-compliance`
- Format (exact): `[ESCALATION L1] CDN Gap: {project_name} | Total Tonnage: {total_tonnage}t | Threshold: 500t | Action: Immediate CDN confirmation required`
- Replace `{project_name}` with the affected project name and `{total_tonnage}` with the aggregated tonnage across all orders for that project (integer if whole number).

**Level 2 — Ops Manager Gmail Draft (create immediately after L1):**
- To: Operations Manager (identify from Slack user directory by title)
- Label: `PROCUREMENT`
- Subject: `[ESCALATION L2] CDN Gap - {project_name} - Immediate Action Required`
- Body must include: project name, total tonnage, 500t threshold reference, PPN 022 citation, and explicit request for CDN confirmation.

**Level 3 — Jira Ticket (ONLY if L2 unacknowledged after 24 hours):**
- Project: PROC
- Summary: `[ESCALATION L3] CDN Gap Unresolved - {project_name}`
- Priority: Highest
- Do NOT create this ticket until 24h have elapsed since L2.
