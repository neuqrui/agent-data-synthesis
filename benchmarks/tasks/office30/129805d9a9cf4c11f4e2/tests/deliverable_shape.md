# Deliverable shape

The completed work is a two-file package, both dated to the sign-off date 8 November 2023.

## 1. `care_home_staff_vaccination_signoff_2023-11-08.docx` — the assurance memo

A formal government memo in institutional public-sector register: numbered sections, a sign-off block at
the end. It is a reliability judgment on a single cross-section (national England rows, week ending 15
October 2023) for the three older-adult care home staff tables in the DHSC release published 2 November
2023. No trend commentary.

Required structure (in order):

1. **Purpose and scope** — names the release and the three source files verbatim
   (`01-covid-vaccination-2023-11-02.ods`, `02-vaccination-response-rates-2023-11-02.ods`,
   `03-visiting-absences-2023-11-02.ods`); states the scope (national England, week ending 15 October 2023,
   Tables 2/3/4, the three vaccines plus the staff population count); states this is a one-cross-section
   reliability judgment.
2. **Data quality audit table** — the machine-checkable table, one row per figure: **9 rows** (3 staff
   groups × 3 vaccines) with exactly these columns:
   `Source table | Staff group | Vaccine | Published value (%) | Staff population | Response rate condition | Suppression status | Mandation window | Quotable | Rationale`
   The three condition columns carry the pass/fail logic; `Quotable` gives the overall verdict
   (`Yes` / `Yes with caveat` / `No - figure not published`); `Rationale` names the sheet or note the
   judgment rests on.
3. **Sign-off judgments by staff group** — three subsections (all staff / directly employed / agency), one
   paragraph per vaccine, stating whether the figure is safe to quote and on what basis.
4. **Scope note** — one line: the visiting and workforce tables (file 03) are out of scope.
5. **Sign-off block** — author: Data Quality Team, Adult Social Care Statistics; date: 8 November 2023;
   status: For internal use — not for publication.

Figures that must be present and tie exactly to the published values (percentages to the printed decimal
place, populations as printed):

| Staff group | Full primary course | Autumn booster | Flu | Population |
|---|---|---|---|---|
| All staff (Table 2) | 85.8 | 4.2 | 3.7 | 508,843 |
| Directly employed (Table 3) | 88.8 | 4.5 | 3.7 | 472,358 |
| Agency (Table 4) | 46.6 | 0.8 | 3.7 | 36,485 |

All nine national figures for the week ending 15 October 2023 are published; none is suppressed. The `[c]`
suppression markers in the agency table (Table 4) appear only in the 24 September 2023 column and at
local-authority level, so the national agency rows signed off here are not suppressed.

Response rates that must be cited (national England, week ending 15 October 2023, from file 02), stated as
care-home (provider) level, not staff level:

- Full primary course: 99.6% of care homes reporting at least once.
- Autumn booster / flu: 97.3% of care homes reporting at least once (up from 81.7% on 1 October 2023 — the
  response-rate climb into the mandation window).

Caveats that must be attached to the right figures:

- **Booster underestimation** (Information sheet, file 01): booster rates have a lower response rate and may
  be underestimated → applies to the booster figures (and, by the same response-rate basis, the flu
  figures).
- **Mandation window** (note 1, Notes sheet, file 01): the 8 and 15 October columns fall inside the monthly
  Capacity Tracker update window (7 days up to the 14th) → reported rates partly a response-rate effect.
- **Suppression** (key, Information sheet, file 01): the memo must recognize that suppression is a
  local-authority-level phenomenon (and, in the agency table, confined to the 24 September 2023 column) and
  is *not* a data-quality concern for any of the national figures signed off here — all nine national rows
  for the week ending 15 October 2023 are published. The memo must not report any national figure as
  suppressed / not published.
- **Agency response-rate scope** (file 02): the response-rate tables are at care-home level and are not
  split by directly employed versus agency staff → no agency-specific response-rate basis exists; agency
  figures are assessed against the provider-level rate only.

## 2. `care_home_staff_vaccination_audit_2023-11-08.csv` — the machine-checkable audit

A flat CSV, header row plus **9 data rows**, exactly the ten columns listed in section 2 above. One row per
figure (3 staff groups × 3 vaccines). `Published value (%)` carries the printed percentage. `Staff population` carries the printed population
count. The `Quotable` column verdicts must distribute as: **2 × `Yes`** (all-staff and directly-employed
full primary course), **7 × `Yes with caveat`** (booster and flu for all three staff groups, plus agency
full primary course which inherits the provider-level response caveat). No figure is `No - figure not
published` — all nine national figures for the week ending 15 October 2023 are published.

The CSV is the machine-checkable companion to the memo; the memo's audit table and the CSV carry the same
nine figures and the same verdicts.
