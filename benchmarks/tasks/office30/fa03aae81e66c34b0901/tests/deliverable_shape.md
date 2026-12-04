# Deliverable shape

Two files in the working directory.

## 1. `vls_q4_2014_verification_memo.md` — verification memo (markdown)

A verification memo, not an essay. Required structure, in this order:

1. **One section per make/model claim** (five claims from the release's "Makes and models of cars"
   page: Ford 15% / Vauxhall 12%; top-five makes 46%; twelve makes over 1m / 74%; Ford Focus ~1.5m
   & Ford Fiesta ~1.4m top licensed models; Ford Fiesta ~129k top new registration plus the 83k /
   81k / 75k followers). Each section must carry:
   - the claim as printed in the release;
   - the table ID and the column (or GB/UK block) the value was pulled from (VEH0209 GB block,
     VEH0261, or VEH0120 `2014q4 Gb`);
   - the value found (exact table value, e.g. 1,450.022 thousand; 4,328,526 cars);
   - the computed share to one decimal where the claim is a percentage (14.6%, 11.9%, 45.3%, 74.5%);
   - a GB/UK geography tag on every figure;
   - a verdict: **confirmed**, **confirmed with note**, or **not reproducible**.
2. **Conflicts section** — every prose/factsheet figure that cannot be reproduced from the tables,
   with the resolution and which surface was privileged. The pack contains one real instance: the
   factsheet's 3.9m new registrations vs 2,973.739 thousand in VEH0150/VEH0152 (tables win).
3. **Data-quality section** — the mess carried over from the tables: the "United Kingdon"
   misspelling and "Region Unknown" row in VEH0130, the garbled "DVLA//DVADfT" source line, the
   footnote-3 retrospective-change caveat on the grant-eligible ULEV series, and the dirty Make
   values in VEH0120 (trailing-space "FORD ", "Missing"/"Unknown Model" rows).

The memo should also include the factsheet ULEV panel as a worked example of a clean verification
(6,121 = 5,715 + 227 = 5,942 grant-eligible; +422% QoQ from 1,173; 15,869 vs 4,359 = +264%).

Substance expectations (the numbers a competent reviewer would have computed from the tables):

| Quantity | Value |
|---|---|
| Total GB car stock, end Q4 2014 (sum of VEH0120 `2014q4 Gb`) | 29,611,487 |
| FORD GB cars / share | 4,328,526 / 14.6% (14.62%) |
| VAUXHALL GB cars / share | 3,530,708 / 11.9% (11.92%) |
| Top-five combined / share | 13,425,523 / 45.3% (45.34%) |
| Makes over 1m | exactly 12 |
| Top-12 combined / share | 22,055,227 / 74.5% (74.48%) |
| Ford Focus licensed GB (VEH0209 GB block) | 1,450.022k (UK block: 1,482.356k — must not be used) |
| Ford Fiesta licensed GB | 1,389.233k |
| 2014 new registrations (VEH0261): Fiesta / Focus / Corsa / Golf | 129.468k / 83.454k / 80.708k / 74.842k |
| 2014 new registrations total (VEH0150/VEH0152) | 2,973.739k |
| ULEV Q4 2014 (VEH0170) | 6,121 total; 5,942 grant-eligible; 1,173 in Q4 2013 |

## 2. `vls_q4_2014_make_model_check.xlsx` — working sheet

- Sheet name: `make_shares`.
- Columns, exactly: `make`, `gb_cars_2014q4`, `share_pct`.
- One row per make with more than 1,000,000 licensed GB cars at end Q4 2014 → exactly 12 rows:
  FORD, VAUXHALL, VOLKSWAGEN, PEUGEOT, BMW, TOYOTA, RENAULT, NISSAN, AUDI, MERCEDES, CITROEN, HONDA.
- Sorted descending by `gb_cars_2014q4`.
- `gb_cars_2014q4`: exact count from summing VEH0120 `2014q4 Gb` per make.
- `share_pct`: make's share of the total GB car stock (29,611,487), to two decimal places
  (e.g. FORD 14.62, HONDA 3.55).
- GB only: no UK column, no UK-derived figures anywhere in the sheet.
