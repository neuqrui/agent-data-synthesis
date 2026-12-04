# Review rubric — G1 tourism release audit workbook

Programmatic checks (row-level extraction fidelity, check-sheet arithmetic,
aggregates, required patterns, and the no-recomputation guard) are applied by the
verifier. This rubric grades only what a reviewer has to judge by reading the
Findings sheet. Score each criterion pass/fail; do not split partial credit.

| # | Criterion | Points |
|---|-----------|--------|
| 1 | The modality gap is stated explicitly: tourism has no digital counterpart (no Table G2), so the physical-plus-digital requirement collapses to the single physical sheet, and the "Visited a museums, galleries, heritage or cultural sites or events while you were away" block is identified as the cross-modal content. The gap is named, not assumed away. | 3 |
| 2 | The weighted-versus-unweighted finding is correctly framed: count ÷ base does not reproduce the published percentage because the published percentages are weighted and the counts/bases are unweighted; this is described as expected, not as an error to correct, and the published weighted figures are carried as-is. | 2 |
| 3 | The audit results are reported with the actual counts (e.g. CI ordering pass on all comparable rows; label-vs-interval agreement on all comparable rows; the 18 Note 1 rows treated as not comparable / null-by-design rather than missing data), with no fabricated exceptions. | 2 |
| 4 | The trend call is defensible against the CIs: the headline participation rate and its no-significant-change status are stated, the only significant movement (1 to 2 nights, +3.48pp) is identified as the sole disjoint-CI mover, and the funding position does not claim growth the intervals do not support. | 2 |
| 5 | Scope is held: the findings discuss Table G1 only, and the release's coverage caveat (adults 16+ in England; devolved-administration surveys out of scope) is respected — no figures from other tables are introduced. | 1 |

Total points: 10
