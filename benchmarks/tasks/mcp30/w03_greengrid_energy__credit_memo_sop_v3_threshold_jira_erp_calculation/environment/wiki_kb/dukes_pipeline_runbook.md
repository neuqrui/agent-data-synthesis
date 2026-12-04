# DUKES Data Pipeline Runbook
Updated: 2026-07-20 | On-Call: GridBot / Sarah Chen

## Daily (06:00 UTC)
1. Ingest DUKES Table 6.2 xlsx into ss-001/ws-001.
2. Compute load factors -> ss-002/ws-003.
3. Check thresholds per SOP v3.2; alert GridBot if breached.

## Weekly (Mon 08:00)
1. Reconcile Table 6.4 ktoe vs Table 6.2 TWh conversion.
2. Verify 2025 totals: 153.0 TWh, 52.1% share, 3.3 GW new.

## Incident Response
- Load factor breach: page on-call within 15 min.
- Data discrepancy >1.0%: freeze pipeline, escalate to CTO.
