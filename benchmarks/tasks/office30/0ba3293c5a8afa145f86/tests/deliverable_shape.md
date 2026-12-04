# Deliverable shape — TiVA worked-example quiz package

Two files, exact filenames, delivered together. Both are plain Office documents —
paragraphs in `Normal` style, a couple of simple tables, no conditional formatting, no
data-validation dropdowns. The substance is the content, not the formatting.

## 1. `TiVA_worked_example_quiz.docx`

A single Word document, in this order:

1. **Title + how-to-use note.** A short facilitator-facing intro: what the quiz is for
   (a comprehension check for the Thursday cross-training session), the audience
   (undergraduate-level economics cohort, strong on gross trade, new to TiVA), and the
   time allowance. Conversational register.
2. **Part A — Worked examples (exactly 3).** Each item states the question, gives the
   learner the inputs, and provides a short step-by-step worked solution.
   - **A1 — The value-added definition (the £1,000 computer).** Inputs: a firm buys
     £600 of inputs and sells a £1,000 computer. The worked solution must arrive at
     gross output = £1,000 and value added = £400, and state the value-added formula
     (value added = sale price − cost of inputs).
   - **A2 — The two car supply chains (Figures 2-1 and 2-2).** The single domestic
     producer registers £2m gross *and* £2m value added; the three-tier fragmented chain
     registers £4.25m gross but only £0.5m value added for the exporting country (£1.5m
     is netted out as foreign value added). The worked solution must identify which
     figure is gross and which is value added in each chain and state why gross measures
     cannot tell the two chains apart.
   - **A3 — The Telecoms RCA worked calculation (Section 5.5).** The report's worked
     example: UK value-added exports in Telecoms ≈ $13bn = 2% of UK total ($570bn);
     world Telecoms value-added exports ≈ $136bn ≈ 1% of world total ($13tn); the RCA
     index = (2% / 1%) ≈ 2. The worked solution must show the index formula
     (RCA = [country's share of world exports in the sector] / [country's share of total
     world exports]) and the step-by-step division.
3. **Part B — Multiple choice (exactly 3 questions).** Each question has exactly 4
   options (labelled A–D) and exactly 1 correct answer. Content is drawn from the
   conceptual core (value-added definition, gross-vs-value-added contrast, RCA index,
   gross-vs-TiVA reconciliation).
4. **Part C — Reconciliation (exactly 2 items).** Each item gives a published figure
   from the report, asks the learner to find the workbook's full-precision value, and to
   state which surface is authoritative.
   - **C1 — Telecoms RCA, 2015 (Table 5-3).** Published 2.17 vs the workbook's
     full-precision value on the `Chapter_5` sheet (2.1735581…).
   - **C2 — EU27's shares of UK exports, 2015 (Table 5-1).** The EU27's share of UK
     gross exports (43.5%) and its share of UK value-added exports (37.0%), checked
     against the same table on the `Chapter_5` sheet.
5. **Answer key.** The correct answer to every item (A1–A3, B1–B3, C1–C2), including the
   correct multiple-choice letters and the authoritative-figure ruling for each
   reconciliation item.
6. **Scoring guide.** Points per item, the total, and a stated pass mark.

## 2. `TiVA_quiz_worked_solutions.xlsx`

A single workbook, plain, for the facilitator's marking. Two sheets:

- **`Reconciliation`** — a table with these columns: `Figure`, `Report source`,
  `Published figure (report)`, `Workbook full-precision value`, `Rounds to published
  (2 dp)?`, `Authoritative surface`. One row per reconciled figure: the Telecoms 2015
  RCA (2.17 / 2.1735581… / yes / published report) and the two EU27 Table 5-1 shares
  (43.5 and 37.0).
- **`Worked_RCA`** — the Section 5.5 Telecoms index built from the UK and world shares,
  with the division shown as a live formula where the computation is the point.

## Numbers that must tie out (internal consistency)

- The £1,000 computer: gross £1,000, inputs £600, value added £400.
- Car chains: single producer £2m gross / £2m value added; fragmented chain £4.25m
  gross / £0.5m value added / £1.5m foreign value added netted out.
- Telecoms RCA worked example: UK $13bn ≈ 2% of $570bn; world $136bn ≈ 1% of $13tn;
  index ≈ 2.
- Reconciliation: published 2.17 reconciles to the workbook's 2.1735581… (rounds to
  2.17 at two decimals); EU27 shares 43.5% (gross) and 37.0% (value added) from
  Table 5-1.
- The authoritative-figure ruling must be consistent everywhere: the *published*
  rounded figure is what the learner is taught; the *workbook* full-precision value is
  what verifies the rounding. The quiz must never instruct the learner to "correct" the
  published table or to treat the unrounded float as the answer.

## Out of scope (must not appear)

- Chapter 6 policy implications; the Appendix B sector case studies (financial services,
  motor vehicles).
- The workbook's rough edges: the mid-list "Total"/"Whole economy" row, the zero-valued
  "Private households with employed persons" sector, the 2016-titled Figure 3-2, and the
  drifted entity names ("United Kiingdom" [sic], "Tele-communications", "China" vs
  "China (People's Republic of)", EU27 vs "EU (excl. UK)").
