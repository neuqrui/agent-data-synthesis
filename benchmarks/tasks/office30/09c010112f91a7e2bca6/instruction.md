Subject: DCMS Q2 release — G1 tourism audit for the NLHF submission

You've got this one because the National Lottery Heritage Fund submission for the
domestic-tourism strand of the programme closes on 16 January, and the numbers in
the evidence pack have to survive their reviewer, who will know the DCMS release.
I've pulled the Participation Survey Q2 release onto your drive —
`01-Participation_Survey_July_to_September_2025-26_Quarter_2_data_tables.ods` —
and I need you to work through Table G1 (tourism, physical) and hand back an audit
workbook I can drop straight into the pack. I need it back by Friday 2 January so
we have the week before close to fold it into the narrative.

Treat the release as authoritative. It's a final, published release — 18/12/2025,
responsible statisticians Thomas Evans and Sharmin Khatun, enquiries
participationsurvey@dcms.gov.uk — and we are not re-deriving anything from it.
The Notes sheet is the whole reason this is more than a copy job: the published
percentages are **weighted**, the counts and bases are **unweighted**, and the
lower/upper estimates are **95% confidence intervals**. So copy the published
weighted percentages exactly as printed, do not recompute a rate from count ÷ base,
and do not "correct" a percentage that looks off — it isn't off, it's weighted.

One thing to flag before you start, because it's the kind of thing that trips a
reviewer up: tourism is the only sector in this release with no digital sheet —
there is no G2. Our brief asks for physical-plus-digital combined coverage, so for
tourism that collapses to the single physical sheet, and the only cross-modal
content in it is the "Visited a museums, galleries, heritage or cultural sites or
events while you were away" block. Say that plainly in the findings; don't assume a
G2 exists and don't quietly drop the modality requirement.

The workbook — name it **`G1_Tourism_Release_Audit_Q2_2025-26.xlsx`** — has three
sheets.

1. **Extracted_Figures.** Every body row of Table G1 — all seven question blocks:
   the headline "Taken a holiday in England in the last 12 months", "Place stayed
   at", "How many nights away", the two "Mode of transport" blocks, the "Visited a
   museums, galleries, heritage or cultural sites or events while you were away"
   block, and "Barriers to taking a holiday in England". Carry the thirteen
   published columns verbatim, with the exact header wording from the source
   (Question, Response Breakdown, the Change label, and the 2025 and 2024
   percentage / lower / upper / count / base columns), and add a fourteenth column,
   **Caveat**. For the Note 1 rows put `Note 1: new question in 2025/26, no 2024
   comparison` in Caveat; for every other row put a dash.

2. **Computed_Checks.** One row per extracted row, the same Question and Response
   Breakdown, then the checks below with this exact output vocabulary:
   - **CI ordering 2025** and **CI ordering 2024** — is lower ≤ point ≤ upper?
     Output `Pass` or `Fail`; for the Note 1 rows the 2024 check is `N/A`.
   - **Unweighted rate 2025 (count / base x 100)** and **Unweighted rate 2024
     (count / base x 100)** — make these live formulas so the arithmetic is
     visible.
   - **Match unweighted vs published 2025** and **Match unweighted vs published
     2024** — does |unweighted rate − published percentage| come within **0.01pp**?
     Output `Match` or `No Match` (`N/A` for the Note 1 rows in 2024).
   - **Label vs interval check** — the release's Change column is a significance
     label, not a literal delta: it says Increase / Decrease / No Change depending
     on whether the two years' 95% CIs overlap. Check the label against the actual
     overlap and output `Match`, `Mismatch`, or `Not comparable` (the Note 1 rows
     are `Not comparable`).
   - **Note vs null check** — the Note 1 marker, not the null, is the authoritative
     signal; confirm the 2024 columns are null exactly where the row is Note 1.
     Output `Match` or `Mismatch`.

3. **Findings.** A short write-up, not a table, that (a) names the modality gap
   above, (b) reports what each check came back with — including the count of rows
   that failed each one — and explains the weighted-versus-unweighted result (why
   count ÷ base does not reproduce the published percentage, and that we carry the
   weighted figures as-is rather than correcting them), and (c) ends with the trend
   call the funding case needs: state the headline participation figure for 2025
   and 2024, the cultural-site visit rate, and the top barrier, each with both
   years' values, then identify which year-on-year movements are actually
   statistically significant (disjoint CIs) versus within the noise, and say
   plainly what the picture supports for the next tranche. Don't claim growth the
   CIs don't support.

The whole thing is scoped to G1 — don't reach into the other tables. If a row in
the source is suppressed it'll show as `N/A` (that's the fewer-than-30-asked /
fewer-than-3-answered suppression rule from the Notes sheet, which is quality
control, not missing data) — report it as such rather than dropping the row.

The source is an ODS workbook; open it with whatever you like (pandas with the odf
engine, or headless LibreOffice) — the point is to read Table G1 and the Notes
sheet and carry their figures through, not to hand-transcribe.
