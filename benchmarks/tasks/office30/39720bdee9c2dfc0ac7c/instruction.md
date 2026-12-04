Subject: 2018 milk-utilisation ledger — year-end close, before the Board pack on Friday

Hi — the December 2018 notice landed this morning (it's the last one of the year, so the
monthly sequence finally closes), and I need the Board's own working ledger of milk
utilisation built out for the four months we actually hold. This is the annual wrap-up of
cheese volumes for the year-end Board pack, and it's taking your time this week instead of
the usual DairyCo price cross-check because the December release is what lets us finish 2018.

We are **not** re-publishing DEFRA's numbers. This is the British Cheese Board's own ledger —
cheese is the centre of gravity, not milk-available. Butter, liquid milk and powder are carried
as the comparison context. The source is the DEFRA "Usage of milk by dairies in the United
Kingdom" monthly notices (the Julie Rumsey / Foss House series, enquiries to
julie.rumsey@defra.gov.uk). I've put the four notices we hold on disk — build the ledger
strictly from the **Figure 4 "Use of milk at UK processors"** table in each one, plus the
**Table A** conversion-factor table in the methodology section:

- `02-milkutil-statsnotice-06sep18.pdf` — July 2018
- `01-milkutil-statsnotice-04oct18.pdf` — August 2018
- `03-milkutil-statsnotice-10jan19.pdf` — November 2018
- `04-milkutil-statsnotice-31jan19.pdf` — December 2018

Each Figure 4 is a five-row table — **milk available to processors (million litres), liquid
milk (ML), cheese ('000 tonnes), butter ('000 tonnes), milk powder ('000 tonnes)** — and every
row carries a prior-month column, a month-on-month %, a 12-month rolling average, and its own
%. Those are the only text-extractable numbers in the notices; Figures 1–3 and 5 are charts and
their bars are not readable, so the cheese-type split (cheddar, territorials, blue vein) and the
powder whole/skim split are **chart-only** and must be treated as assumptions, not as numbers
you read off a bar.

**Deliverable — one workbook, no companion memo.** Save it as
`bcb_milk_utilisation_ledger_2018.xlsx` with these five tabs, in this order:
`Figure 4 ledger`, `Table A`, `Assumptions`, `Milk used`, `Residual`.

The `Figure 4 ledger` tab is the spine. One row per month-and-product (4 months × 5 products =
20 rows). Use `Month` values `Jul-18` / `Aug-18` / `Nov-18` / `Dec-18` and `Product` values exactly
`Milk available`, `Liquid milk`, `Cheese`, `Butter`, `Milk powder`. The columns, in order:

`Month | Product | Source file | Published own | Published prior-month | Published MoM % |
Published 12-mo rolling | Published rolling prior-month | Published rolling MoM % |
Recomputed MoM % (printed table) | MoM flag (printed table) | MoM base (own-figure authority) |
Recomputed MoM % (own-figure) | Own-figure MoM flag | Reconstructed prior-year |
Recomputed YoY %`

The published columns (D–I) are transcribed **verbatim** from each notice's Figure 4 — carry each
value at the precision the source actually printed it. Note the convention shifts mid-series:
cheese is whole-number in the July and August notices but one-decimal in November and December.
Do not normalise the July/August rows to one decimal; that inconsistency is real and a downstream
reader will want to see it.

The judgment lives in the last columns, and there are **three kinds of value** you must keep
structurally distinct so a colleague can tell a DEFRA number from one you computed:

1. **Delta verification (columns J–K).** Recompute every month-on-month % from the displayed,
   rounded cells in that month's own table — `(Published own − Published prior-month) /
   Published prior-month`. DEFRA computes its percentages on unrounded values, so where your
   recomputed figure disagrees with the published % by more than **0.2 percentage points**, put
   `MISMATCH` in the flag column; otherwise `ok`. A dozen or so flags are expected across the
   series — that is correct, not an error.

2. **Pristine authority (columns L–N).** Each release's *own* figure for a month is the sole
   authority for that month; do not let a later notice's prior-month column overrule it. The
   prior-month columns that a later notice prints for the same month carry cross-release revision
   drift (e.g. the August notice shows July milk-available as 1,161 where July's own is 1,167; the
   December notice shows November as 1,118 where November's own is 1,122). Transcribe those
   prior-month columns for reference, but for the own-figure MoM use the prior month's *own*
   figure as the base — and only where that prior month is one of our four (so August is based on
   July's own, December on November's own; July and November have no in-corpus prior month, so
   those columns are `n/a`). Flag those the same 0.2 pp way. The point of this column is that the
   pristine policy can *create* a delta that no longer matches the publisher's — leave it visible.

3. **Prior-year reconstruction (columns O–P).** The same-month-last-year value is printed nowhere,
   but it is recoverable by rolling algebra: `x(t−12) = roll(t−1) + x(t) − roll(t)`, i.e.
   `Published rolling prior-month + Published own − Published 12-mo rolling`. Recompute the YoY %
   as `(Published own − Reconstructed prior-year) / Reconstructed prior-year`. These are derived,
   not published — the ledger must make that obvious.

The `Table A` tab is the lookup the whole conversion hangs on — transcribe the full
"litres of milk to produce 1 kg of product" table from the methodology section (butter, each
cheese type, condensed milk, the three milk-powder variants, cream, yoghurt). It is identical
across all four files.

The `Assumptions` tab holds the within-product mix as a small table with columns
`Component | Assumed share` — one row per component, labelled exactly
`Cheese - Cheddar`, `Cheese - Long-life territorials`, `Cheese - Short-life territorials`,
`Cheese - Blue vein`, then a `Cheese - Total` row; and `Powder - Whole`, `Powder - Skim`, then a
`Powder - Total` row. Each group's total row sums to 1.00. The shares themselves are your
documented judgment (the source only gives the cheese/powder totals, not the within-product
split), not a transcription; cheddar should be dominant, consistent with the notices' own line
that cheddar is "the most popular cheese by far". Below the table, add a short written note on
each policy above (mix basis, residual, pristine, delta, precision, prior-year).

The `Milk used` tab converts the published tonnes back into litres of milk each product consumed —
the reconciliation a cheese monitor actually wants (what share of the milk pool went to cheese vs
butter vs powder vs liquid). One row per month-and-component: `Month | Component | Quantity |
Unit | Conversion factor (L/kg) | Milk used (ML)`. For each month there is a `Liquid milk` row and
a `Butter` row (both unsplit), one row per assumed cheese type, and one row per assumed powder
variant. Split cheese and powder by the assumed mix, apply each component's Table A factor, and
remember the unit: a value in '000 tonnes times a litres/kg factor lands directly in million litres
(1 '000 tonnes = 10⁶ kg). Liquid milk is already in ML (factor 1.0).

The `Residual` tab is the part that separates a careful ledger from a fudged one. Carry the gap
between milk available (own) and the sum of milk allocated to the tracked products as an explicit
**unallocated residual** line per month — `Month | Total allocated (ML) | Milk available (own, ML) |
Unallocated residual (ML) | Residual as % of milk available`. That residual is the chart-only
products (cream, yoghurt, condensed milk, etc.). **Do not** tune the mix to force the components
to sum to milk available — a large, documented residual is the correct, professional answer; a
column that magically sums to the total is wrong.

Build it with whatever spreadsheet tooling you like (openpyxl or the like) rather than hand-rolling
the file. When you're done, a colleague opening the workbook should be able to trace every number
back to a specific Figure 4 cell or Table A factor in one of the four notices, and see — without
being told — which numbers DEFRA published, which you derived, and where the two disagree.
