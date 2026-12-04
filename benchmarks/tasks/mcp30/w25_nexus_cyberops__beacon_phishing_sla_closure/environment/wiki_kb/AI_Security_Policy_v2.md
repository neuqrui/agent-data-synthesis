# AI Cyber Security Policy v2.0 (ACTIVE)
Effective: 2024-04-15 | Ref: DSIT AI Cyber Security Survey (Apr 2024)

## Scope
Applies to all AI/ML systems in client environments. Per DSIT survey: 47% of AI-using businesses had NO specific AI cyber security practices; 13% unsure. Nexus mandates 100% of managed AI workloads have documented threat models within 30 days of onboarding.

## Requirements
- All AI systems undergo adversarial robustness testing (poisoning, backdoor, evasion) per Queen's University Belfast taxonomy.
- ChatGPT and LLM plugin usage (38% adoption per DSIT) requires DLP controls.
- AI lifecycle risk assessment at each stage: data ingestion, training, inference, deployment (Grant Thornton / MMU framework).

## Thresholds
- Model drift >5% accuracy drop triggers SEV-2 review.
- Unauthorised AI API calls >100/hr triggers automatic SEV-1 containment.
- Exception: Research/sandbox environments exempt from SEV-1 auto-containment but must log all calls.
