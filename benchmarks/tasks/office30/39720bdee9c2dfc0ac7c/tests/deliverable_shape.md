# Deliverable shape — `bcb_milk_utilisation_ledger_2018.xlsx`

A single populated Excel workbook (no companion memo, no audit JSON). Five tabs, in this order.
The test of a correct file: a colleague can trace every number to a specific Figure 4 cell or
Table A factor in one of the four DEFRA notices, and can see which numbers DEFRA published, which
the analyst derived, and where they disagree.

## Tab 1 — `Figure 4 ledger` (the spine)

One row per month-and-product: **4 months (Jul-18, Aug-18, Nov-18, Dec-18) × 5 products
(Milk available, Liquid milk, Cheese, Butter, Milk powder) = 20 data rows.** Columns, in order:

| # | Column | Kind | Content |
|---|--------|------|---------|
| A | Month | key | `Jul-18` / `Aug-18` / `Nov-18` / `Dec-18` |
| B | Product | key | Milk available / Liquid milk / Cheese / Butter / Milk powder |
| C | Source file | key | the notice filename for that month (e.g. `02-milkutil-statsnotice-06sep18.pdf`) |
| D | Published own | published | the month's own Figure 4 figure, verbatim, at the source's printed precision |
| E | Published prior-month | published | the prior-month column as printed in that month's table (carries revision drift) |
| F | Published MoM % | published | the month-on-month % as printed |
| G | Published 12-mo rolling | published | the 12-month rolling average as printed |
| H | Published rolling prior-month | published | the rolling average's prior-month column as printed |
| I | Published rolling MoM % | published | the rolling % as printed |
| J | Recomputed MoM % (printed table) | derived | `(D − E) / E`, from the displayed rounded cells |
| K | MoM flag (printed table) | derived | `MISMATCH` if \|J − F\| > 0.2 pp else `ok` |
| L | MoM base (own-figure authority) | derived | prior month's **own** figure (Aug←Jul-own, Dec←Nov-own); `n/a` for Jul/Nov |
| M | Recomputed MoM % (own-figure) | derived | `(D − L) / L`; `n/a` for Jul/Nov |
| N | Own-figure MoM flag | derived | `MISMATCH` if \|M − F\| > 0.2 pp else `ok`; `n/a` for Jul/Nov |
| O | Reconstructed prior-year | derived | `H + D − G` (rolling algebra: x(t−12) = roll(t−1) + x(t) − roll(t)) |
| P | Recomputed YoY % | derived | `(D − O) / O` |

Published columns D–I are transcribed verbatim (units: milk available & liquid in million litres;
cheese, butter, powder in '000 tonnes). Precision is kept as printed — cheese is whole-number in
Jul/Aug (39) and one-decimal in Nov/Dec (35.8, 40.4).

## Tab 2 — `Table A`

The full conversion-factor table from the methodology section, columns `Product |
Conversion factor (litres/kg)`, 15 rows: Butter (from Cream) 2.04, Cheddar 9.5, Other Long Life
Territorials 9.2, Short life Territorials 8.1, Blue vein 9.1, Mozarella 9.8, Cottage cheese /
Fromage frais 3.6, Soft cheese 8, Non-specified cheese 9.7, Condensed Milk 2.7, Milk Powder (from
Whole milk) 8.5, Milk Powder (from Skim milk) 10.1, Milk Powder (from Cream) 12.3, Cream (from
cream) 1, Yoghurt 1.1.

## Tab 3 — `Assumptions`

A small mix table, columns `Component | Assumed share`, with one row per component and a total per
group (each total = 1.00):
- Cheese — Cheddar, Long-life territorials, Short-life territorials, Blue vein (cheese total = 1.00)
- Powder — Whole, Skim (powder total = 1.00)

Cheddar is the dominant share. Followed by short written notes covering: mix basis (chart-only,
assumed not transcribed), residual policy, pristine policy (own figure is authority; prior-month
columns carry drift), delta verification (0.2 pp flag threshold), precision convention, and
prior-year reconstruction.

## Tab 4 — `Milk used`

One row per month-and-component: **4 months × 8 components = 32 data rows.** Columns:
`Month | Component | Quantity | Unit | Conversion factor (L/kg) | Milk used (ML)`. Per month: a
`Liquid milk` row (Quantity = the ML figure, factor 1.0), a `Butter` row, one row per assumed
cheese type (Quantity = cheese own × share, factor = its Table A factor), and one row per assumed
powder variant (Quantity = powder own × share, factor = its Table A factor). Unit note: a value in
'000 tonnes × a litres/kg factor lands directly in million litres (1 '000 tonnes = 10⁶ kg), so
`Milk used (ML) = Quantity × Conversion factor`.

## Tab 5 — `Residual`

One row per month (4 rows). Columns: `Month | Total allocated (ML) | Milk available (own, ML) |
Unallocated residual (ML) | Residual as % of milk available`. `Total allocated` = sum of that
month's `Milk used` rows; `Milk available` = the own figure; `Unallocated residual` = available −
allocated (the chart-only products — cream, yoghurt, condensed, etc.), carried as an explicit line
and **not** forced to zero (expect ~150 ML, ~13–15% of available).

## Cross-cutting
- Live formulas (not pasted constants) for the derived columns (J, K, L, M, N, O, P), the Milk
  used conversions, and the Residual arithmetic.
- No stray columns (no notes/comment/audit column inside the ledger).
- The file is exactly `bcb_milk_utilisation_ledger_2018.xlsx`.
