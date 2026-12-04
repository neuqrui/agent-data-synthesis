# Rubric — DMSS register, audit script and findings memo

Objective, machine-checkable facts (file presence, the 26-entry schema, tier
counts, the recomputed discrepancy values, entity reconciliation, section order,
and cross-file consistency) are graded by the programmatic assertions in
`assertions.json`. This rubric grades only the judgement the program cannot
cleanly check. Each criterion is binary: met or not met.

| # | Criterion | Points |
|---|-----------|:------:|
| 1 | **Tier mapping is defensible, not mechanical.** Every section-one course is assigned to a Figure 2 tier for a reason tied to the index's stated audience and depth of content (or, where the audience is blank, to the resource type and the review's description of that provider). At least the two clear universal-tier awareness courses (e.g. Capacity's one-day awareness, Tameside's Politics of Poverty) and the two clear specialist-tier advisory courses (CPAG's welfare-rights/benefits, Citizens Advice's welfare-benefits/tax-credits/employment-law) are placed correctly, and no course is left unmapped or given a tier with no rationale. | 3 |
| 2 | **The underserved-tier inference is a real read, not a label.** The memo identifies the specialist tier as the gap and justifies it with the register's own evidence — the thin count of specialist-tier courses *and* the review's finding that none of the substance-misuse / parenting courses it examined referenced poverty or disadvantage — rather than merely asserting "specialist" with no support. | 3 |
| 3 | **Authority rules are recorded and reproducible.** The memo states, for each kind of conflict (index name vs review name; stated percentage vs recomputed percentage; prose tier definition vs implied tier), which surface won and why, so a second person could redo the reconciliation and audit and reach the same register. | 2 |
| 4 | **Entity reconciliation is complete and correctly represented.** All seven variant families are collapsed to one canonical name each with the variants recorded as aliases, and the two CPAG index entries (a section-one training course and a section-two resource organisation) are handled with an explicit, stated decision (kept as two entries under one canonical organisation) rather than silently merged or silently duplicated. | 2 |
| 5 | **Memo is appropriately scoped and professional.** It reads as a short internal findings memo (not a restatement of the prompt, not a padded report): it leads with purpose, keeps the discrepancies to the three recomputation failures plus the structural numbering note, and its Limitations section honestly concedes that the tier mapping is judgement where the index left fields blank. | 2 |

**Total points: 12**
