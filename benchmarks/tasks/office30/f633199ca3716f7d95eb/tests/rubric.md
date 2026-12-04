# Reviewer rubric — Felixstowe container audit pack

The programmatic checks (see `assertions.json`) verify structure, the specific tied-out
figures, the freight-units discrepancy, the stale European block, and the country-mix total.
This rubric covers the judgment those checks cannot see. Score each criterion binary
(pass / fail); a criterion passes only if the workbook clearly demonstrates it.

## Criteria (15 points)

| # | Criterion | Points |
|---|-----------|:------:|
| 1 | **Cross-file tie-out is actually shown, not asserted.** The UK total is decomposed into the major-port total (port0102) and the minor-port total (port0115) on the Tie-out sheet, and the inwards/outwards split is built from the separate (b) inward and (c) outward blocks of port0102 rather than read from one cell. A reviewer can follow the major + minor = UK total arithmetic. | 3 |
| 2 | **The freight-units discrepancy is handled with judgment, not a rote pass.** The 15.3M claim is logged FAIL (not PASS) with a Note that explains the gap is larger than the release's rounding step — i.e. the worker recognised it as a genuine discrepancy rather than forcing it to pass or silently omitting it. | 3 |
| 3 | **The stale European 2010 tonnage block is identified and contained.** The worker noticed the port0305 2010 "all cargo" block duplicates the 2009 block, logged it as a FINDING, and did not present the 2010 European tonnage ranking as current data. | 3 |
| 4 | **Data-quality log reflects real engagement with the files.** The Data quality sheet names at least three genuine quirks actually present in the package (stacked blocks in port0102, subtotal rows in port0117, the 2009 arrivals column in port0302, the entity-name mismatches, or the string-typed year headers / '- ' cells in port0101), each with a specific location and how it was handled — not generic boilerplate. | 2 |
| 5 | **Basis breaks are flagged, not spanned.** The Felixstowe series sheet annotates the 2005 container comparability break and the 2000 major-port threshold change (and the 1988 GB→UK change if the series is extended), and no growth rate or trend is computed across a flagged break. | 2 |
| 6 | **Internal consistency across sheets.** Felixstowe's 2011 tonnage, container units, and all-unitised total agree between the Tie-out, the series, and the country-mix sheets (e.g. the country-mix grand total ties to the port's all-unitised figure); entity names and units are used consistently throughout. | 2 |

**Total points: 15**

A pack that passes the programmatic checks but fails criteria 1–3 has the right numbers and
the wrong work — it copied figures instead of tying them out. Criteria 4–6 are the difference
between a professional audit and a paste job.
