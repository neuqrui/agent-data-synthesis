# Incident Response SLA & Credit Policy (v2.0 - ACTIVE)
*Supersedes v1.0 (2024-06-01). Effective 2026-01-01. Owner: Priya Raman (SOC Director).*

## Severity Tiers & Response Targets
| Tier | Definition | First Response | Containment |
|------|-----------|----------------|-------------|
| SEV1 | Confirmed breach / active exfiltration / ransomware | 15 minutes | 4 hours |
| SEV2 | Credential compromise, phishing with compromise | 1 hour | 24 hours |
| SEV3 | Suspicious activity, single-host anomaly | 4 hours | 72 hours |
| SEV4 | Low-severity / informational | Next business day | 5 business days |

## SLA Credit Formula
- SEV1 breach of first-response: **25% of monthly fee (MRR)**
- SEV2 breach: **10% of MRR**
- SEV3/SEV4: no automatic credit
- **Cap:** total credits in a calendar month <= 25% of MRR
- **Exception 1:** credits waived if delay caused by client-side access denial (documented in audit_log)
- **Exception 2:** SMB-tier clients (MRR < $10,000) are **not eligible** for SLA credits per contract
- Provisional credits require CISO sign-off before invoicing.

## Auto-Escalation Rule
An incident auto-escalates to SEV1 review when the triage score >= 8 (see `siem_alert_triage.md`).
