# Deliverable shape — `PCAR_Section2_digital_subform.docx`

A single Word (.docx) file. It is a **scoped digital sub-form** for PCAR v1.6 Section 2 only (fields 2.1–2.21) — the pilot slice of the estate-records migration. It is not the full PCAR and must not extend into Sections 1, 3 or 4. It re-expresses the print form's fields for digital capture and restates the operational rules the blank form hides in its header and field instructions, in the sub-form's own voice (not verbatim copy, not a separate companion document).

## File
- Name: `PCAR_Section2_digital_subform.docx`
- Format: Microsoft Word (.docx)
- Plain Office features are fine (Normal-style paragraphs, one table, a few bullets). No data-validation dropdowns, conditional formatting, or merged-cell virtuosity is required.

## Required structure (three parts, in this order)

1. **How to use this sub-form** — a short block that (a) tells the completing officer to submit to `nationalpropertycontrols@cabinetoffice.gov.uk` before the critical date, and (b) restates the rules that apply to this section:
   - **Critical date** — the *earlier* of the event date (lease expiry / break option date) or the latest date for legal notification to the landlord.
   - **Civil Estate shortcut** — existing Civil Estate occupation does not use the sub-form; approval is by email to the NPC inbox.
   - **Metric standard** — sq.m for size, GBP/m2 for price, with the two conversion multipliers carried through: **10.764** (GBP/sq.ft → GBP/m2) and **0.0929** (sq.ft → sq.m).
   - **EPC top quartile** — proposed office property must achieve an EPC within the top quartile as set annually by the Department for Levelling Up, Housing and Communities.
   - **Reconciled policy positions** — the presumption against new office leases, the SR21 5% efficiency target, and the Plan-for-London restriction on ALBs in Central London, each reconciled into a single instruction with a note on which source surface was treated as authoritative.
   - **Data standard** — property details consistent with the Government Property Data Standard; e-Pims reference for existing assets.

2. **Field map — Section 2 (2.1–2.21)** — one row per field (21 rows), with columns for: field reference, field label, **digital capture type**, **columns held** (current / proposed / both), and the **instruction** the completing officer applies. The full option list must be spelled out for **Region (2.4, 14 options)** and **Transaction Type (2.5, 14 options)**.

3. **Design notes and source discrepancies** — the recorded decisions that make the work auditable: the 2.9 label/instruction correction, the dual-column (current/proposed) handling, the single-select vs multi-select calls, and the authoring-residue handling.

## Field-type contract (the load-bearing judgment)

Per-field digital capture type must be chosen by data semantics, not applied uniformly:

| Field | Required capture type | Why |
|-------|----------------------|-----|
| 2.4 Region | **Single-select (select one)** | Print idiom "(Delete all but correct option)" is a single-choice field; exactly one region. |
| 2.5 Transaction Type | **Single-select (select one)** | Same single-choice idiom; exactly one transaction type. |
| 2.6 Sensitivity | Yes / No | Binary security-sensitive flag. |
| 2.17 Security of Tenure | Yes / No | Binary (1954 Act Part II right). |
| 2.19 Alienation provisions | Yes / No | Binary (assign/sublet/share right). |
| 2.21 Sustainability factors | **Multi-select (select all that apply)** + text | Several factors (climate adaptation, biodiversity, embodied carbon, sustainable transport) legitimately apply to one proposal. |
| 2.8 Floor Area | Number (sq.m) | Metric numeric. |
| 2.9 FTE site allocation | Number (FTEs/m2) | Density = FTEs ÷ sq.m (see correction below). |
| 2.11 Rent p.a. / Purchase Price | Number (GBP) | Metric GBP. |
| 2.14 Break Clause(s) | Date + notice | Feeds the critical date. |
| 2.1, 2.2, 2.3, 2.7, 2.10, 2.12, 2.13, 2.15, 2.16, 2.18, 2.20 | Text (or text/% / text breakdown) | Free-form capture. |

## Substantive content that must be present

- **All 21 field references** 2.1–2.21 and **all 21 field labels** from the PCAR survive into the sub-form.
- **Full 14-item Region list**: East of England, East Midlands, Greater London, National (use for multiple property portfolios), North East, North West, Northern Ireland, Scotland, South East, South West, TfL Zone 1, Wales, West Midlands, Yorkshire and Humber.
- **Full 14-item Transaction Type list**: Acquisition: freehold, Acquisition: long leasehold, Agreement for lease, Development, Lease regear, Lease renewal, Licence renewal, New lease, New licence, Non-exercise break clause, Sale and leaseback, Serviced office, Surrender (with and without re-grant), Tenancy At Will.
- **The 2.9 correction**: field 2.9 is labelled "FTEs/m2" but the PCAR v1.6 instruction computes the inverse (sq.m ÷ FTEs). The sub-form must report density as **FTEs / sq.m** (the label's standard metric) and record the correction — not silently transcribe the inverted arithmetic.
- **Dual-column decisions**: the Current/Proposed layout does not apply uniformly. Fields with no meaningful current value (e.g. 2.12 Incentives, 2.18 Cost of exiting) are captured proposed-only; fields with no meaningful proposed value (e.g. 2.3 e-Pims, 2.10 Utilisation) are captured current-only. The decision must be explicit per field.
- **Authoring residue handled**: the stray lone period in the 2.19 cell and the doubled spacing ("OccupyingOrganisation", "newlicences") in the source are not carried into the sub-form.

## What is NOT part of this deliverable

- Sections 1 (Departmental details), 3 (Strategic fit), 4 (Commercial assurance) content.
- A v1.7 revision of the whole form.
- Verbatim copy of the form's header rules (they must be restated and scoped).
