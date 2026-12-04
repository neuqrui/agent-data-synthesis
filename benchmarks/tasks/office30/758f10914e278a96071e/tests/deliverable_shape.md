# Deliverable shape

Two files, both required.

## 1. `milk_utilisation_q4_2015_table.xlsx`

A single-sheet workbook (one sheet only) holding the consolidated month × product × milk-type
matrix for the Q4 2015 window (October, November, December 2015) in **long form**: one row per
month-and-product.

- **Required columns, in this order and with these exact names:** `Month`, `Product`, `Total`,
  `Whole milk`, `Skim milk`, `Cream`. The `Month` values are exactly `Oct 2015`, `Nov 2015` and
  `Dec 2015`. All volume figures in '000 litres (state the unit in the sheet title, not in the
  column headers).
- **Metric columns (worker's choice):** at minimum a month-on-month change on the total, and a
  note on which figures are current (as-published vs revised). The exact names of the extra
  columns are the worker's call.
- **Rows:** every product and sub-row from Table 1 of each of the three notices, for each of the
  three months — the total row, liquid milk, butter, cheese, the six cheese sub-rows (Cheddar,
  other long life territorials, Cheshire, other short life territorials, blue vein, other cheese),
  cream, the three cream fat bands (48% and over, 29% to 48%, under 29%), other, and
  sub-sales / stock-change / wastage. That is 16 products × 3 months = 48 data rows.
- **Values:** transcribed as published. Suppression markers carried verbatim: `..` (not available),
  `-` (not applicable), `(d)` (confidential cream-for-cheese folded into the Other row), `(e)`
  (confidential Cheshire whole-milk folded into Other short life territorials). The Cheshire row
  reads `(e)` in October and November and `949` in December. As in the source, the cheese sub-rows
  report only their whole-milk figure (the Total cell is blank; Skim and Cream are `..`), the cream
  row's Whole and Skim cells are blank, and the cream fat bands report only their cream figure
  (Total blank, Whole/Skim `-`).
- **Fidelity:** the milk-type columns (whole + skim + cream) tie to the stated total exactly in all
  three months; the product rows sum to within 1–2 ('000 litres) of the total in October and
  November (exactly in December) — expected rounding per note (c), not errors.

## 2. `milk_utilisation_q4_2015_memo.docx`

A short market-commentary memo, in the sector's own frame, that answers the pinned question —
**was the November dip broad-based or product-specific?** — with the table embedded as support.

- **Answer (the substance):** the November dip was **product-specific, not broad-based** — cheese
  (−9.9%, 208,483 → 187,845) and the Other / powders-yoghurt-condensed row (−7.8%, 159,617 →
  147,171) drove it, while liquid milk fell only 1.8% (446,602 → 438,657) and the sub-sales /
  stock-change row rose 4.7%. December then rebounds on cheese (+19.9%) and Other (+9.6%) while
  butter keeps sliding (20,609 → 20,215 → 18,993).
- **Revision-aware:** states which figures are current (October and November as-published and
  superseded by the December release's Q4 revisions; December current) and presents the December
  month-on-month consistently with that choice (as-published recompute +7.2% vs the published
  +7.8%, which uses the revised November base).
- **Caveats documented:** the product-row rounding gaps are expected (note c), the suppression
  conventions are explained, the Cheshire de-suppression breaks comparability of the Other short
  life territorials row, the year-on-year percentages are unverifiable from the three files
  provided, and the page-1 pie chart is not an authoritative surface (all numbers rest on Table 1).
- **Frame and audience:** written for the named users of the series — AHDB DairyCo, Dairy UK, the
  British Cheese Board, the EU Commission under Council Directive 96/16/EC — in the
  liquid-to-cheese-rotation frame, not as a neutral restatement of the headline percentages.
