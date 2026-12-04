# Incident Runbook - Ad Spend Anomalies v1.4
Updated 2025-05-20

## Detection
- Alert: hourly spend > 2x trailing 7-day average.
- CPC spike > 30% above baseline for 2 consecutive hours.

## Response
1. Pause campaign in Google Ads (status PAUSED).
2. Post in Slack #ad-ops with campaign ID and spend delta.
3. Check Mailchimp for duplicate sends (max 1 per 24h per subscriber).
4. Log in Airtable base Incidents, table Ad_Spend_Alerts.
5. Notify account owner via Gmail within 30 min.

## Resolution
- Delta < 500 GBP: auto-resume after 1h cooldown.
- Delta >= 500 GBP: manual review by Senior Media Buyer.
- Delta >= 5000 GBP: escalate to Director; freeze all campaigns.

## Post-Mortem
- Required for incidents > 1000 GBP. Document in Airtable within 48h.
