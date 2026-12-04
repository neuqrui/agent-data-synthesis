# Deliverable shape — Aldermere youth arts & heritage programme (16–18)

Two files, produced by the evaluation lead for the division director and the council finance team, ahead of the 18 December 2026 budget-panel funding decision. Both files sit in the same shared-drive folder; the framework's narrative and the schedule's figures must reconcile exactly.

## File 1: `Aldermere Youth Programme_Evaluation Framework_2026-11-30.docx`

A multi-section Word document (Normal-style paragraphs, a few plain tables). Required sections, in this order:

1. **Programme overview and purpose** — the 16–18 offer (arts participation, heritage visits, library engagement, sport element with the leisure trust), why the framework exists now (funding decision against it), the evidence base named (Fujiwara, Kudrna, Cornwall, Laffan & Dolan, March 2015, DCMS/CASE), and the upper-bound caveat stated up front.
2. **Logic model** — the engagement chain reconstructed from the report's Annex A.2 prose (Figures 1–2 are embedded images and are not OCR-able): engagement → short-term outcomes → intermediate outcomes → overarching outcomes, with the honest note that not every activity maps to every channel (audience vs participation; no culture–depression channel; no sport–education channel in this evidence base).
3. **Indicators and expected effects** — a table keyed to the report's per-person estimates: one row per activity × channel (GP savings, psychotherapy savings, cashable subtotal, QALY value [sport only], education private/public/total [2009 prices]), population totals on the report's basis, the exact annex figures where the summary rounds, the channel-separation rule, the education chain (14.1%/14.6%/9.4% intention effects × 7% conversion → 0.99%/1.02%/0.66% attendance effects, applied to OECD 2013 gender-averaged benefits), and the library fragility flag.
4. **Data collection and analysis** — a multi-year panel (baseline, midline, endline) built for fixed-effects estimation and randomised encouragement of engagement (the report's Annex D upgrade path); what is measured at each wave, mirroring the report's variable definitions; intention measured separately from behaviour and why (7% conversion, 10%-level significance); analysis conventions (two-stage education chain, HM Treasury discounting, uprating 2009-price values to the decision year).
5. **Governance, roles and timeline** — named roles (division director, evaluation lead, youth coordinators, finance team, leisure trust), a milestone table from the 18 Dec 2026 decision through the endline wave and the causal-upgrade report, and the rule that the schedule is the single source of truth for values.

## File 2: `Aldermere Youth Programme_Valuation Schedule_2026-11-30.xlsx`

Three sheets, exactly named. Plain workbook: header row bold, no conditional formatting, formulas only where the computation is the point.

### Sheet `Valuation`
Columns: `Activity`, `Channel`, `Per-person value (£)`, `Population total (£/yr, England, report basis)`, `Addable with other channels?`, `Source (report table)`, `Authority note`.
Rows: per activity (`Arts (audience)`, `Arts (participation)`, `Heritage`, `Library`, `Sport (all sports)`) × channel:
- `GP visit savings`, `Psychotherapy savings`, `GP + psychotherapy subtotal (cashable)` for all five activities (per-person and exact annex population totals; subtotal = the two cashable channels only, per the report's different-services note).
- `QALY value (depression risk reduction)` for `Sport (all sports)` only — addability column and authority note state it is NICE willingness-to-pay, not a cashable saving, and sport-specific in this evidence base.
- `Education - private benefits (2009 prices)`, `Education - public benefits (2009 prices)`, `Education - total net benefits (2009 prices)` for `Arts (participation)`, `Heritage`, `Library` (2009 prices; uprating required; population total "n/a — not estimated at population level in report").
- A `Sport (all sports)` education row reading "Not estimated" with the reason (no significant sport effect on education intention).
- The library education rows carry the FRAGILE flag (report C.3.1 over-estimation caveat + the implausibly small printed standard errors in Table 12).

### Sheet `Assumptions`
Columns: `Parameter`, `Value`, `Source`, `Notes`. Must cover at minimum: GP visit unit cost (£37, PSSRU 2013, from £192/hr × 11.7-minute consultation) and the 10-visits/year assumption for the 6+ cohort; psychotherapy unit cost (£58, PSSRU 2013) and the 26-sessions/year assumption; the QALY chain (Revicki & Wood 1998 moderate-depression utility 0.63 → 0.37 QALY loss → £20,000 NICE threshold; per-person £39.96 via 0.002 QALY improvement); the 7% intention-to-behaviour conversion (Table 13, 10%-level significance); the population-scaling method (ONS England population, June 2013 × Taking Part 2012/13 participation rates); the HM Treasury discount-rate convention for impacts over time; the uprating requirement for 2009-price education values; the OECD 2013 male/female private (£254,900/£227,400) and public (£85,600/£74,600) tertiary-education benefits and their gender averages (£241,150/£80,100); and the upper-bound evidence caveat.

### Sheet `Education`
Columns: `Activity`, `Intention effect (Table 12)`, `Conversion (Table 13)`, `Cross-product (unrounded)`, `Behaviour effect (Table 14)`, `OECD private avg (£, 2009)`, `OECD public avg (£, 2009)`, `Private benefit per person (£, 2009)`, `Public benefit per person (£, 2009)`, `Total net benefit per person (£, 2009)`, `Flag`.
Rows for `Arts (participation)` (0.141 × 0.07 = 0.00987 → £2,380.15 / £790.59 / £3,170.74), `Heritage` (0.146 × 0.07 = 0.01022 → £2,464.55 / £818.62 / £3,283.18), `Library` (0.094 × 0.07 = 0.00658 → £1,586.77 / £527.06 / £2,113.83, with the FRAGILE flag), and `Sport (all sports)` ("Not significant" / n/a). The cross-product and per-person benefit cells are live formulas (intention × conversion; cross-product × OECD average), not pasted values.

## Cross-file consistency
Every figure in the framework's narrative appears in the schedule with the same value, the same source table, and the same caveat. Activity and channel labels are identical across both files. Where the report's summary and annex differ in precision, both files carry the annex's exact figures.
