# Deliverable shape — 2015/16 AS/A level reform baseline package

The completed work is a two-file package: a Word evaluation plan (primary) and an Excel baseline
workbook (the board-level tables the plan's indicators are computed from). The numbers in the two files
must tie. Both are produced from the board-level appendix tables of the 2015/16 entries release, not
from the rounded commentary headlines.

## File 1 — `AS_A_level_reform_evaluation_plan_2015-16.docx` (Word, primary)

A formal official-statistics evaluation plan. Ten sections, in this order:

1. **Purpose and scope** — what the framework does; that it is a baseline, not a trend; single-year
   (2015/16) window; headline findings taken as reported (no reform-adjusted / dual-basis indicators).
2. **Background: the 2015/16 reform** — AS and A level now separate (AS results no longer count towards
   the A level grade); the **thirteen reformed AS subjects** named (art and design, biology, business,
   chemistry, computing, economics, English language, English language and literature, English
   literature, history, physics, psychology, sociology); AS/A level reported jointly as "A level" in
   2015/16, split reported from next year.
3. **Data sources and provenance** — appendix Tables 1–3 (Ofqual/16/6120, 10 November 2016) as the
   authoritative source for values; the companion data workbook for cross-checking; the pre-release
   access list as provenance only.
4. **Scope decisions** — boards in scope (AQA, Pearson, OCR, WJEC, CCEA) with ICAA(E) excluded and the
   reason (last awarded GCSEs in 2013, blank from 2014); baseline window 2015/16 alone; treatment of the
   headline as reported.
5. **Baseline indicators** — the eight indicators, each defined on 2015/16 board-level counts with 2014/15
   and 2015/16 values and the reported change (table).
6. **Findings for 2015/16, as reported** — the reported 17% A level (incl. AS) entry decrease, the 28%
   A level late-entry decrease (139,800 → 100,700), the GCSE comparisons, and the note that 2015/16 is
   the first full reform year.
7. **Limitations and cautions** — the rounding caveat (Total carried as published; computed board sums
   recorded), the 2-decimal proportion convention, the Index-sheet "GCE entries" naming discrepancy.
8. **Roles and responsibilities** — generic internal roles (evaluation lead, research team, statistics
   producer, exam boards as data providers).
9. **Timeline** — baseline agreed now; first year-on-year application with the 2016/17 release.
10. **References** — the release, the data workbook, the pre-release access list, the reform facts.

### Required content (substance)
- All thirteen reformed AS subjects named.
- ICAA(E) exclusion documented with the 2013 / blank-from-2014 rationale.
- Rounding handling: Total carried as published, with the two computed board sums recorded (A level late
  entries 100,800 vs published 100,700; GCSE total entries 16,841,500 vs published 16,841,400).
- Index-sheet naming discrepancy noted; "A level (including AS)" used throughout.
- Reported findings: 17% A level entry decrease, 28% A level late-entry decrease, 139,800 → 100,700.
- The statement that 2015/16 is the reform's first full year and the framework is a baseline, not a trend.

## File 2 — `AS_A_level_reform_baseline_2015-16.xlsx` (Excel)

Three sheets.

### Sheet `Baseline` — the 2015/16 board-level grid
Columns: `Year`, `Measure`, `AQA`, `Pearson`, `OCR`, `WJEC`, `CCEA`, `Total (published)`,
`Sum of boards (computed)`. Exactly 10 measure rows, all `Year` = `2015/16`:

| Measure | AQA | Pearson | OCR | WJEC | CCEA | Total (published) | Sum of boards (computed) |
|---|---|---|---|---|---|---|---|
| GCSE certifications | 2,365,400 | 1,616,700 | 818,600 | 686,000 | 148,400 | 5,635,100 | 5,635,100 |
| A level certifications | 930,400 | 537,600 | 480,000 | 197,800 | 70,400 | 2,216,200 | 2,216,200 |
| GCSE ontime entries | 6,679,300 | 4,226,100 | 2,511,100 | 2,422,200 | 470,300 | 16,309,000 | 16,309,000 |
| GCSE late entries | 268,700 | 146,900 | 69,200 | 29,200 | 18,400 | 532,400 | 532,400 |
| GCSE total entries | 6,948,000 | 4,373,000 | 2,580,300 | 2,451,400 | 488,800 | 16,841,400 | 16,841,500 |
| A level ontime entries | 2,010,500 | 1,302,400 | 878,400 | 440,300 | 175,200 | 4,806,800 | 4,806,800 |
| A level late entries | 35,400 | 31,200 | 27,700 | 4,800 | 1,700 | 100,700 | 100,800 |
| A level total entries | 2,045,900 | 1,333,600 | 906,200 | 445,000 | 176,900 | 4,907,600 | 4,907,600 |
| GCSE late-entry proportion | 3.87 | 3.36 | 2.68 | 1.19 | 3.77 | 3.16 | — |
| A level late-entry proportion | 1.73 | 2.34 | 3.06 | 1.07 | 0.95 | 2.05 | — |

Counts as published (nearest 100); proportions at two decimals as published (the "Sum of boards" column
is left blank for the two proportion rows — summing proportions is not meaningful). No ICAA(E) column.

### Sheet `Indicators` — the eight indicators
Columns: `ID`, `Indicator`, `Definition`, `2014/15`, `2015/16`, `Change`, `Reported change`.

| ID | Indicator | 2014/15 | 2015/16 | Reported change |
|---|---|---|---|---|
| I1 | A level (including AS) total entries | 5,923,300 | 4,907,600 | 17% decrease |
| I2 | A level (including AS) late entries | 139,800 | 100,700 | 28% decrease |
| I3 | A level late-entry proportion | 2.36 | 2.05 | around 2% |
| I4 | GCSE total entries | 17,015,600 | 16,841,400 | 1% decrease |
| I5 | GCSE late entries | 547,200 | 532,400 | 3% decrease |
| I6 | GCSE late-entry proportion | 3.22 | 3.16 | around 3% |
| I7 | GCSE certifications | 5,707,200 | 5,635,100 | 1% decrease |
| I8 | A level (including AS) certifications | 2,416,000 | 2,216,200 | 8% decrease |

The `Change` column is formula-driven (`=2014/15 − 2015/16`); a formula is appropriate where the change
is the point.

### Sheet `Scope & notes`
Provenance (release, data workbook, pre-release list), the scope decisions (boards, ICAA(E) exclusion,
baseline window, headline-as-reported), the rounding/reconciliation handling (Total as published; the two
computed board sums), and the naming note.

## Cross-file consistency (load-bearing)
- The 2015/16 values in the plan's indicator table equal the workbook's `Indicators` sheet (and the
  Baseline sheet totals).
- The plan's stated rounding mismatches (100,800 and 16,841,500) equal the workbook's `Sum of boards
  (computed)` column.
- Entity names, dates, and the "A level (including AS)" label are spelled the same across both files.
