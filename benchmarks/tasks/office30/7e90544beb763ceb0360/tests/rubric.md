# Review rubric — SB24 growth fact-check

The programmatic assertions (`assertions.json`) grade the objective facts: the
corrected figures, the CSV log's shape, rows, and statuses, and the reviewed
document's required content and section order. This rubric grades the things a
machine cannot cleanly check — whether the reviewer actually *saw* the two live
tensions in the sources and documented them with defensible, source-located
reasoning. A reviewer who merely swaps numbers without catching the split and
the attribution will pass most programmatic checks and still fail here.

## Reviewer's judgment and documentation

| # | Criterion | Points |
|---|-----------|--------|
| 1 | The reviewer caught the Class 4 self-employed NICs rate split: the comment on that correction names *both* the report narrative's "9% to 6%" and the table's "8% to 6%", and justifies printing the table's figure (the 2p cut, consistent with the "further 2p cut" framing). | 3 |
| 2 | The reviewer caught the "progressive" attribution: the comment attributes the "progressive impact" finding to the *distributional analysis* (not the Budget Report) **and** flags that the claim is in tension with the table's largest costed line items (CGT property cut, MDR/FHL abolition, non-dom reform) falling on property owners and the wealthy. | 3 |
| 3 | The reviewer caught the head-total problem: the comment explains that Table 5.1 prints no total for the "Backing business and boosting growth" head and that its footnotes disclaim exact sums, so the quoted total must not stand. | 2 |
| 4 | The reviewer caught the scope problem: the comment identifies the Class 2/3 NICs freeze and the CBAM as "Previously announced policy" (Table 5.1 rows 38/39) and not new Spring Budget decisions. | 2 |
| 5 | The reviewed document's "Reviewer's comments" section has at least six numbered comments, and each comment names a specific source file and a specific locator (row number, paragraph, or footnote). | 2 |
| 6 | The fact-check log is complete and internally consistent: one row per load-bearing claim in the draft, every `status` is one of `correct` / `incorrect` / `misattributed` / `out_of_scope`, and every non-`correct` row carries a substantive `reviewer_note` (not a bare "wrong"). | 3 |

**Penalties** (deducted from the total, not added to it): −2 if the reviewer
failed to catch the Class 4 split (printed 8%→6% or 9%→6% with no comment
naming both); −2 if the reviewer left the "progressive" finding attributed to
the Budget Report; −1 if any correction in the reviewed doc has no source
locator.

Total points: 15
