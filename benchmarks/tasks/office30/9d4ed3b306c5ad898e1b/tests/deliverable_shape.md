# Deliverable shape

This file is the structural contract for the deliverable. It specifies the shape of the work — the file, sheet, columns, the lines that must be present, and the presentation rules. It does **not** contain the figures: every value must be extracted from PESA 2010 (Table 1.1, 2009-10 column, and Table 3.6) and reconciled by the author.

## File
- **Name:** `TME_2009-10_budgetary_category_snapshot.xlsx`
- **Sheet:** `Snapshot` (single sheet)
- **Unit:** £ million, figures exactly as published in PESA 2010 (Cm 7890), 2009-10 column.

## Columns
`Line` | `Category` | `Value (£m)` | `Rank` | `Note` | `Check`

- `Value (£m)` holds plain numbers (the researcher copies them straight out).
- `Check` holds the live tie-out formulas (sum of control totals, each residual, the Table 3.6 identity sum, the net change) so the reconciliation is auditable rather than pasted.
- `Rank` is populated only for the 21 sub-lines (1 = largest by absolute value); control totals, the published TME, and the reconciliation rows are left unranked.

## Categories (as printed in Table 1.1)
`Resource DEL`, `Resource departmental AME`, `Resource other AME`, `Capital DEL`, `Capital departmental AME`, `Capital other AME` — plus `Reconciliation` for the tie-out rows and `TME` for the published aggregate.

## Row content

**21 sub-lines** (Table 1.1, 2009-10 column), each ranked 1–21 by absolute value:

| Category | Lines to include |
|---|---|
| Resource departmental AME | Social security benefits, Tax credits, Net public service pensions, National lottery, BBC domestic services, Student loans, Non-cash items, Financial sector interventions, Other departmental expenditure |
| Resource other AME | Net expenditure transfers to the EC, Locally financed expenditure, Central government gross debt interest, Accounting adjustments |
| Capital departmental AME | National lottery, BBC domestic services, Student loans, Financial sector interventions, Other departmental expenditure |
| Capital other AME | Locally financed expenditure, Public corporations' own-financed capital expenditure, Accounting adjustments |

Offsetting lines (both Accounting adjustments, both Financial sector interventions, Net expenditure transfers to the EC) are shown **net as published** and flagged in `Note`; the two Financial sector interventions lines cite the Box 5.A (Chapter 5) treatment.

**4 control totals:** Total resource DEL, Total resource AME, Total capital DEL, Total capital AME.

**Published aggregate:** Total Managed Expenditure (as published).

**Reconciliation rows** (Category = Reconciliation), each with a live formula in `Check`:
- Sum of the four control totals
- Residual: control totals less published TME
- Table 3.6: plans in PESA 2009
- Table 3.6: transfers and classification changes
- Table 3.6: other changes
- Table 3.6: identity sum (plans + transfers + other changes)
- Table 3.6 residual: published TME less identity sum
- Net change in TME: PESA 2009 plan to estimated outturn

**Status row:** a single sentence stating whether the tie-out is clean and, if not, the size of the residual; carrying the net delta from the PESA 2009 plan; and citing the tables used (Table 1.1, Table 3.6, Box 5.A).

## What it must NOT contain
- No restatement / comparability caveats re-derived by the author (figures are as-published).
- No driver breakdown of the net move, no Chapter 3 policy narrative.
- No departmental or functional (Chapter 5) breakdown — this is the budgetary-category build-up only.
