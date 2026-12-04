# Review rubric — VLS Q4 2014 make/model verification

Programmatic checks (file presence, sheet shape, per-make counts and shares, memo figures and
structure) are handled by `assertions.json`. This rubric covers what a reviewer judges by reading:

| # | Criterion | Points |
|---|-----------|--------|
| 1 | The memo's verdicts are defensible and correctly graded: the Ford 15% claim is flagged as a rounded-up claim (14.6% to one decimal) rather than marked a clean confirm, and the top-five 46% claim is explained as a rounding artifact (aggregate is 45.3%) rather than silently accepted or wrongly rejected. | 3 |
| 2 | The conflicts section privileges the tables over the factsheet: it names the 3.9m factsheet headline as not reproducible, gives the table figure (2,973.739k / 2.97m from VEH0150 or VEH0152), states which surface was privileged, and does not average or blend the two. | 3 |
| 3 | Geography discipline: every model-level and share figure in the memo is tagged GB or UK, and the memo shows awareness that VEH0209 carries a separate UK block (e.g. notes the Focus UK figure 1,482.356k is not the figure supporting the release's GB claim). No UK value is used to verify a GB claim. | 3 |
| 4 | The data-quality section carries the real mess rather than scrubbing it: the "United Kingdon" misspelling and/or "Region Unknown" row, the garbled "DVLA//DVADfT" source line, and the footnote-3 caveat that grant-eligible ULEV data may be revised retrospectively. | 2 |
| 5 | The memo reads as a verification record, not a summary of the release: each claim section names the table ID and the column/block used, shows the exact value found, and the rounding gap between the printed claim and the computed figure is stated rather than papered over. | 2 |

Total points: 13
