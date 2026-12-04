# Review rubric — TN Group 1 evidence extract + cover note

Programmatic checks (see `assertions.json`) carry the objective weight: file presence, CSV schema, row coverage, point-estimate values against the report's authoritative surfaces, flag values, memo section order, and memo-to-table number reconciliation. The criteria below grade what a reviewer inside the department would check that a script cannot: the quality of the adjudication work and the memo's fitness for the appendix.

| # | Criterion | Points |
|---|-----------|--------|
| 1 | Every row flagged `mislabeled_column` (Figure 10) carries an `adjudication_note` that identifies the printed difference as A/C-1 (PSM comparator basis), shows the arithmetic for at least the t+1 case (143/103 − 1 = 39%, not 143/117 − 1 = 22%), and states that the raw-control basis implied by the column header was not used. | 3 |
| 2 | The memo's "Conflicts adjudicated, and flags carried into the extract" section addresses all four conflict types that actually occur (`range_vs_point`, `mislabeled_column`, `rounded_intermediate`, `rounded_share`), each with the concrete example that pins it (Future Fifty/Upscale point pairs vs executive-summary ranges; Figure 10 header; "around 98" vs 96.6; Future Fifty FY18-19 printed £418,005 vs recomputed £434,047 from the rounded 8% share), and each framed as a recorded adjudication rather than a silent correction. | 3 |
| 3 | The memo's "Caveats to carry into the business case" section carries at least three of the report's own caveats relevant to Group 1: Fintech/Cyber/Applied AI are anticipated-only (not directly estimated); the 25% uplift should be heavily caveated for Future Fifty and Upscale (disaggregated estimate nearer the lower bound); costs are approximations (pro-rata overhead allocation, likely to over-estimate for high-direct-cost initiatives), and the report does not recommend cost-benefit ratios. | 2 |
| 4 | The memo introduces no number that is absent from `TN_Group1_evidence_extract.csv` (every cited figure is findable in the table), and the "Naming" section states the canonical names and the Northern Stars / Rising Stars split. | 2 |
| 5 | The memo reads as a departmental submission: plain prose, five numbered sections in the required order, source cited as Tech Nation Impact Evaluation, Frontier Economics Ltd, prepared for DCMS, May 2020, no branding, no layout ornament. | 1 |

Total points: 11
