# Deliverable shape — SB24 growth fact-check

Two files, both delivered to the desk.

## 1. `SB24_growth_reviewed.docx`

The reporter's draft, returned with the fact-check applied. Structure:

- **Headline** — unchanged: "Spring Budget 2024: the growth package".
- **Standfirst** — unchanged.
- **Body** — the reporter's seven paragraphs, in the reporter's voice, with the
  wrong or unsupported figures corrected inline (wrong number replaced with the
  right one, or the unsupported figure removed and the sentence reworked).
  Corrections are marked with a bracketed reference `[n]` that points to the
  matching numbered comment.
- **"Reviewer's comments"** section (bold heading) at the end — one numbered
  comment per correction. Each comment states what was changed, **names the
  source file** it rests on, and gives a **specific locator** (Table 5.1 row
  number, report paragraph, or table footnote).

The body must reflect these corrected / repositioned figures (the rest of the
draft's correct figures stay as the reporter wrote them):

| Item | Corrected value |
|------|-----------------|
| Class 4 self-employed NICs | reduced **from 8% to 6%** (the table's figure, not the narrative's 9%→6%) |
| "Largest ever cut" | attributed to **Spring Budget 2024 + Autumn Statement 2023 combined** |
| VAT registration threshold | £90,000 **from 1 April 2024** (deregistration £88,000) |
| Business-head total | the quoted **£155m total is removed** (no head total in Table 5.1; footnotes disclaim exact sums) |
| Film credit budget | **under £15 million** (not "up to £25 million") |
| Non-dom effective date | **6 April 2025** (not 6 April 2024); £2,805m in 2026-27 |
| "Progressive impact" | attributed to the **distributional analysis**, with the tension vs the table's largest line items noted |
| Class 2/3 NICs freeze + CBAM | flagged as **previously announced** (not new Budget decisions) |

Retained correct figures that must survive: employee NICs 10%→8%; £9,360m
(2024-25); 29 million workers; £28,000 / £650; 28,000 businesses; 53% film
credit; 40% film-studio business rates; underlying debt 92.9% of GDP by
2028-29; borrowing £39.4bn / 1.2% of GDP by 2028-29; DMO NFR £265.3bn for
2024-25; the gilt split (£95.3bn short / £82.1bn medium / £49.0bn long
conventional, £28.9bn index-linked, £10.0bn unallocated).

## 2. `SB24_growth_factcheck_log.csv`

One row per load-bearing claim in the draft. Columns, exactly, in this order:

`claim_id`, `section`, `draft_claim`, `status`, `correction`, `source_file`,
`source_locator`, `reviewer_note`

- `claim_id` — short unique id (e.g. C01…).
- `section` — the part of the story the claim belongs to (NICs, VAT, Film/AV,
  Non-dom, Progressive, Fiscal, Previously announced).
- `draft_claim` — the claim as it appears in the reporter's draft.
- `status` — exactly one of `correct`, `incorrect`, `misattributed`,
  `out_of_scope`.
- `correction` — the corrected text (or `-` when `status` is `correct`).
- `source_file` — which of the three sources the call rests on.
- `source_locator` — the row / paragraph / footnote it rests on.
- `reviewer_note` — a substantive note; for any non-`correct` row it must
  explain the call, not just say "wrong".

The log must cover every load-bearing figure (≈20 claims) and must classify the
Class 4 rate, the "largest ever cut" attribution, the VAT date, the film budget,
the non-dom date, the "progressive" attribution, the business-head total, and
the previously-announced measures as non-`correct`.
