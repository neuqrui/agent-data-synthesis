# Rubric — CTF vs LISA 2024/25 reconciliation workbook

Programmatic checks (see `assertions.json`) pin the numbers, the tolerance
column, the named anomalies, and the period alignment. This rubric grades only
what a reviewer would have to read to judge — the quality of the reconciliation
judgment, not the surface.

| Criterion | Points |
|---|---|
| **Period-convention framing is correct and explicit.** The Period_Note states that CTF is an as-of *stock* (5 April 2025) and LISA is a tax-year *flow* (2024 to 2025 = 6 April 2024 to 5 April 2025), that the two align at the 2024/25 boundary, and — critically — that they measure different quantities and must not be read as the same figure or netted. A note that merely restates the two dates without the stock-vs-flow distinction, or that treats them as directly comparable, fails. | 3 |
| **The CTF rounding is carried, not hidden.** The tolerance column shows the value-band sum and its difference against the published "All" total for the CTF account-count rows (Stakeholder +1k, Non-Stakeholder −1k, All-types 0), and the resolution states the published "All" is authoritative with the difference treated as a rounding tolerance. Fails if a band was edited to force the tie, or the discrepancy is silently dropped. | 3 |
| **The 2020/21 LISA charge discrepancy is flagged, not restated.** The anomaly log names the tax year 2020 to 2021, gives the observed ~20% ratio (≈£34.46m charges on ≈£172.28m unauthorised value), and resolves it by flagging — ideally noting the release states the charge was reduced to 20% that year — rather than restating the published figure to force 25%. Fails if the number is "corrected" to 25%, or if the year is not named. | 3 |
| **The missing 2021 CTF category is handled, not imputed.** The anomaly log records that Table 1e (as of 5 April 2021) omits the "Matured Previously (Continuing)" row and that it was excluded from any roll-up rather than filled with an invented value. Fails if a value is imputed for the absent row, or the absence is not acknowledged. | 2 |
| **Institutional register and re-derivability.** The workbook reads as something an institutional counterparty can trust: units are kept as published (CTF in thousands of accounts and £ million; LISA in headcounts and whole £), every value is traceable to a named source table, and no figure is rescaled or rounded in a way that breaks the tie to the source. Fails if units are silently rescaled, source attribution is missing, or the framing reads as an internal scratch file rather than a client-facing reconciliation. | 2 |

**Total points: 13**
