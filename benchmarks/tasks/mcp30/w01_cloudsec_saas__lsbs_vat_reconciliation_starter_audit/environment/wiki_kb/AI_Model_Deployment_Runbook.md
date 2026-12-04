# AI Model Deployment Runbook (v1.3)
**Updated:** 2026-05-20 | **Owner:** Platform Engineering

## Pre-Deployment Checklist
1. Adversarial training complete (≥500 iterations, loss < 0.01)
2. Certifiable defence active (certification radius ≥ 0.3)
3. White-box threat model passed (Queen's Belfast taxonomy)
4. Black-box pen test: < 5% success on 1000 probes
5. PII tokenization verified on all I/O paths
6. Model card updated with known vulnerabilities
7. Rollback plan tested (RTO < 2h)

## Deployment Steps
1. Canary (5% traffic) → monitor 4h: error < 1%, p99 < 200ms
2. 25% traffic → 2h
3. 100% rollout
4. Post-deploy: 24h enhanced monitoring (3 std-dev threshold)

## Rollback Triggers
- Error > 5% for 15 min → auto-rollback
- PII in outputs → immediate rollback + Tier 1 incident
- Backdoor trigger → full quarantine + forensics

## AI Lifecycle (per Mindgard 2024)
Design → Development → Deployment → Operation
