# Cargo Categorisation & Coding Policy (ACTIVE - v2.1, effective 2025-03-01)

## Classification Flowchart
1. Determine how cargo is carried (container, ro-ro, bulk, liquid).
2. Assign category code:
   - Containers: 31 (20ft), 32 (40ft), 33 (45ft), 34 (other)
   - Ro-ro: 51 (general), 54 (trade vehicles)
   - Dry bulk: 21 (ore/scrap), 24 (wood pellets), 29 (wood chip)
   - Liquid bulk: 11-13, 19
   - Other: 91 (wood pulp), 92 (iron/steel product)

## Common Miscoding Errors (MUST FIX within 5 business days)
| Error | Wrong Code | Correct Code |
|-------|-----------|--------------|
| Wood pulp as wood chip | 29 | 91 |
| Iron/steel product as ore | 21 | 92 |
| Trade vehicle as general ro-ro | 51 | 54 |

## TEU vs Units
- 1 TEU = 1 x 20ft container equivalent.
- Report in **units** on MSD2X; convert to TEU only for internal dashboards.
- 2015 unitised traffic: 23.6 million units (+6% vs 2014's 22.8M).

## Approval & Escalation
- Single-entry correction: analyst self-approves.
- Batch correction > 10 entries: Compliance Lead approval required.
- Systemic coding error (> 50 entries): escalate to Director, file incident in Zendesk.

## Exemption
- Minor ports (< 10,000 tonnes) use MSD5 form; this policy does not apply.
