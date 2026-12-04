# SIEM Alert Triage Runbook (PB-IR-04, ACTIVE)
Owner: Tom Okafor. Applies to all managed clients.

## Triage Score Formula
`score = base(severity) + 2 x (correlated alerts on same client within 24h)`
Base: CRITICAL=6, HIGH=4, MEDIUM=2, LOW=1.
Correlated = same client_id, overlapping asset or source IP.

## Thresholds
- score >= 8: auto-escalate to SEV1 review, page SOC Director
- score 5-7: SEV2 queue, analyst triage within 1 hour
- score < 5: SEV3/SEV4 queue
- **Exemption:** alerts tagged `false_positive` in the prior 30 days do not count toward correlation.

## Worked Example
AL-9001 (CRITICAL, base 6) + AL-9002, AL-9003, AL-9014 (3 correlated, +6) = **12** -> SEV1 review.
