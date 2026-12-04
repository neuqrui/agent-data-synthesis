# Customer Data Protection Policy (v3.0 - ACTIVE)
**Owner:** DPO Office | **Effective:** 2026-01-15 | **Review:** 2026-07-15

## Data Classification Tiers
| Tier | Data Type | Retention | Encryption | Access |
|------|-----------|-----------|------------|--------|
| 1 (Restricted) | PII, model training data, API keys | 90 days | AES-256 + HSM | CISO approval |
| 2 (Confidential) | Business metrics, deal data | 2 years | AES-256 | Role-based |
| 3 (Internal) | Support tickets, logs | 1 year | TLS at rest | Team-level |
| 4 (Public) | Marketing, docs | Indefinite | N/A | Public |

## Numeric Thresholds
- PII exposure > 100 records → Tier 1 (4h SLA)
- PII exposure 10–100 records → Tier 2 (8h SLA)
- PII exposure < 10 records → Tier 3 (24h SLA)
- Model training data breach: ANY volume → Tier 1 (immediate)

## AI-Specific Provisions
- All AI I/O containing PII must be tokenized before storage.
- LLM plugin integrations MUST use zero-retention mode (Grant Thornton plugin leak case).
- Adversarial training datasets segregated from production (Mindgard rec §3.4).

## Exception / Exemption Clauses
- Starter tier, <10 employees: retention reduced to 30 days for Tier 3.
- Academic partnerships: Tier 2 shareable under NDA with DPO sign-off.
- Sole traders (70% of 4.1m cohort per LSBS 2023): exempt from annual audit; quarterly self-attestation.

## Approval Limits
- Data deletion > 10,000 records: CISO + DPO dual approval
- Cross-border transfer: DPO + Legal
- AI retraining with customer data: ML Security + DPO
