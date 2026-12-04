# Review rubric — DCMS May 2024 annual harmonization

Programmatic checks (in `assertions.json`) carry the objective weight: file presence, table shapes, row values that must tie to the source, derived-metric correctness, the note metrics, and the negative guards. This rubric grades the judgment and fidelity a script cannot cleanly check. Score each criterion as met / not met.

| # | Criterion | Points |
|---|-----------|:------:|
| 1 | **Residuals framed as expected, not errors.** The comparability notes present the subsector-to-sector tie-out gaps as expected rounding/overlap artifacts, state that the published sector totals and subsectors were retained unmodified (not corrected, zeroed, or re-rounded), and do not describe any residual as a data error or a defect that was fixed. | 3 |
| 2 | **Overlap explained, not hidden.** The notes correctly attribute the All DCMS total being lower than the sum of the individual sectors to sector overlap (shared SIC codes), state that shares are therefore not additive, and give the 2023 overlap amount alongside the residual table so a reader understands why the totals don't sum. | 2 |
| 3 | **Non-specialist register.** The notes read as plain language for fund teams / client-facing analysts — short sections, no unexplained jargon — and cover all seven required topics (price basis, Tourism exclusion, provisional status, overlap, rounding/tie-out, Civil Society, data-quality flags) in a way a non-statistician could act on. | 2 |
| 4 | **Honest representation of the awkward cases.** SIC 4763 is carried forward under the Cultural Sector as published with a one-line flag (not silently reclassified, not dropped); Civil Society is represented as non-SIC-decomposable via the NPISH methodology rather than an invented subsector breakdown; the `Crafts2` → `Crafts` rename is documented rather than left as residue. | 3 |
| 5 | **Fidelity to the source.** No published figure was altered to make a total add up; the 2023 `[r]` provisional flag is preserved (column `gva_2023_r`); and the notes do not overstate precision or present provisional 2023 levels as final. | 2 |

**Total points: 12**

A delivery that zeroes the rounding gaps, collapses the duplicated SIC codes into a single row, reclassifies 4763, or drops the 2022-price / provisional / Tourism caveats fails criteria 1, 4, or 5 respectively — these are the failure modes this pass exists to catch.
