# HVAC Emergency Runbook - Grand Ballroom

## Trigger
HVAC tripped or failed in Grand Ballroom (Solstice Edinburgh, 12 Royal Mile).

## Immediate Actions (0-30 min)
1. Confirm fault via BMS panel (Room B-01).
2. File URGENT ticket in HubSpot (hs_pipeline: Maintenance).
3. Notify Events Coordinator (Tom Reeves) and GM (Sarah Chen) via Slack #events-ops.
4. If event within 72h: activate backup portable units (2x 50kW, stored in B-03).

## Escalation
- 30 min unresolved: call Highland AV Systems (sales@highlandav.com, on-call 24/7).
- 2h unresolved: engage secondary contractor (per vendor contract SLA).
- 4h unresolved: notify client; invoke force-majeure clause if event > GBP 50,000.

## Post-Incident
- Root cause analysis within 48h.
- Update this runbook if new failure mode identified.
- Log in QuickBooks as maintenance expense (account: Repairs & Maintenance).
