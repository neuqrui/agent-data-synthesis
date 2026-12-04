# RUNBOOK-001: Delivery Delay Response
**Trigger:** Order >48h past promised delivery date.
## Steps
1. Confirm delay cause (logistics, port, weather) within 2h.
2. Notify account contact via email + Slack #supply-chain.
3. If stock at customer <15-day threshold (SOP-002 S1): escalate to COO, offer 5% credit on next order.
4. Update Salesforce case priority to High, set is_escalated=true.
5. Send revised ETA within 4h of confirmation.
6. Log root cause in Airtable "Stock Levels" base.
## Escalation
- >72h delay: VP Ops + customer phone call.
- >5 days: Executive sponsor outreach, 10% credit (requires VP approval per SOP-001 S3).
## References
- Food Pocketbook 2016 Ch3: UK production-to-supply ratio, warehouse stock levels.
- SOP-002 S3 escalation matrix.
