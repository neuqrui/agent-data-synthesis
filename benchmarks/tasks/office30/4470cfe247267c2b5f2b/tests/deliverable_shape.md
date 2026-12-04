# Deliverable shape — `Halcyon_IN01_grid_2Dec26.xlsx`

The completed work is a single Excel workbook with exactly two tabs. It is a
working grid of the IN01 (v13.0, 08/26) application for Halcyon Field Equipment,
plus the exception log built alongside it. It is not a form replica, not a
chart, not a deck — it is the flat table a company secretary would check against
the form before the paper is posted.

## Tab 1 — `IN01 grid`

Flat table, one row per form field. Columns, in order:

| Column | Contents |
|---|---|
| `Section` | The IN01 part the field sits in: `Part 1` (company details), `Part 2` (officers), `Part 4` (guarantee), `Part 5` (PSC), `Part 6`–`Part 9` (consents/statements/compliance), `Presenter`, `Filing`. |
| `Field ref` | The form's own reference, with an instance qualifier where the section repeats: `A1`…`A10`, `D1 (Director 2)`, `D5 (Director 3)`, `G1 (Subscriber 1)`, `I1`, `I8`, `L1`, `M1`, `N1`, `P1`, `Presenter`, `Where to send`, `Filing date`. |
| `Field` | The field's label, in the form's own wording (e.g. `Full forename(s)`, `Month and year of birth`, `Date of birth (full)`, `Companies House personal code`, `Amount guaranteed`, `Subscriber authentication 2`). |
| `Value` | The value entered. Tick-boxes carry the box's own wording: `Ticked` / `Not ticked`. Deliberately uncompleted sections say `Not completed`. The I5 PSC personal code is recorded as left blank (e.g. `(left blank — see EX-04)`) — never an invented code, never a placeholder. |
| `Public record` | `Yes` or `No`. `No` applies to: usual residential addresses (D4/I4), the day of the date of birth (D3/I3), identity verification details including personal codes (D5/I5), and the registered email (A10). Everything else is `Yes`. |
| `Notes` | Free text: the source (mandate section), the routing decision, the exception cross-reference. |

### Content that must be present

- **Part 1 (A1–A10).** Name `HALCYON FIELD EQUIPMENT` (A1); A2 not ticked; A3
  ticked (name-ending exemption — only tickable because A4 is a guarantee
  company); A4 `Private limited by guarantee`; A5 SIC codes 26510 and 46520;
  A6 `Scotland`; A7 the Glasgow registered office address; A8 Option 1 model
  articles, private-limited-by-guarantee box; A9 not ticked; A10 the
  registered email, flagged `Public record: No`.
- **Part 2 — three full D1–D6 blocks**, one per director, mutually distinct:
  - Director 1: Dr RUTH ELLISON, 03/1974 (D1) / 14 March 1974 (D3), code
    AB23-CD45-6789, D6 matches verified name.
  - Director 2: Mr IAN MACRAE (submitted spelling), 09/1981 / 27 September
    1981, code GH56-JK78-9012, D6 does not match — `Preferred name`.
  - Director 3: Ms PRIYA RATHOR — the block that spills onto the `sec-d`
    continuation page — 01/1990 / 05 January 1990, code LM90-NP12-3456, D6
    matches.
  - Each block carries the service address, the DOB split (month/year at D1,
    full date at D3), the residential address (off the public record), the
    ticked identity-verification box, and the 11-character personal code
    (off the public record).
- **Part 4 G1 — three subscribers** (the same three people, in the same order),
  each with forename/surname, address, `Amount guaranteed: GBP 100`, and class
  of member not applicable (one class).
- **Part 5 — H1 ticked; I1–I6 for the single PSC** (IAN MACRAE, same person as
  Director 2; I6 carries the same `Preferred name` position as D6); I5
  verification ticked but personal code left blank; **I8 ticked** on the
  significant-influence-or-control box — control via the firm Halcyon
  Partnerships, whose members have the right to exercise, or actually exercise,
  significant influence or control over the company (no percentage band is
  tickable: a guarantee company has no issued shares); I7 and I9 recorded as
  not completed.
- **L1, M1, N1** ticked; **P1** delivered by the subscribers and authenticated
  by all three (RUTH ELLISON, IAN MACRAE, PRIYA RATHOR); presenter block
  (Morag Firth, company secretary, at the registered office, telephone);
  `Where to send` = Companies House, Crown Way, Cardiff, CF14 3UZ (the Cardiff
  main office applies despite the Scottish registered office); fee GBP 76;
  filing date 2 December 2026.
- **Part 3 (F1–F3) is absent from the grid entirely** — no share capital, so no
  statement of capital, no prescribed particulars, no initial shareholdings.

## Tab 2 — `Exception log`

One row per issue, in the order encountered. Columns, in order:
`Exception ID` (EX-01, EX-02, …), `Section`, `Field`, `Issue type`
(one of: `Conflict`, `Missing value`, `Name mismatch`, `Judgment call`,
`Routing`), `Details`, `Resolution`.

The seven rows:

1. **EX-01 — Conflict** (A4): the board minute says "public limited company";
   the mandate and the form agree on a private company limited by guarantee.
   Resolved in favour of the guarantee structure; the minute's wording treated
   as a drafting carry-over.
2. **EX-02 — Judgment call** (A3): the exemption is only available to private
   companies limited by guarantee meeting the stated conditions; A4 checked
   first, condition met, A3 ticked.
3. **EX-03 — Name mismatch** (D1/D6 and I1/I6): submitted name IAN MACRAE vs
   verified name Ian MacRae; entered as the mandate gives it, `Preferred name`
   ticked at both D6 and I6, carried consistently.
4. **EX-04 — Missing value** (I5): the PSC's personal code is in no source;
   field left blank, no code invented or borrowed, I5 verification box still
   ticked (s1110A), chase the code before filing if required.
5. **EX-05 — Routing** (A6/A7): Scottish registered office, but the form's
   "Where to send" panel sends all documents to the Cardiff main office
   (Crown Way, CF14 3UZ); A7 remains the Glasgow address.
6. **EX-06 — Judgment call** (A8): Option 1 model-articles box checked against
   A4 before ticking; the private-limited-by-guarantee box is the one that
   applies.
7. **EX-07 — Judgment call** (I8): control runs through the firm Halcyon
   Partnerships, so I8 applies rather than I7 or I9; the mandate's facts
   support the "significant influence or control" box, and no percentage band
   is tickable because the company has no issued shares. I8 ticked on that box
   only; I7 and I9 not completed.

## Style

Plain workbook. Bold header row on each tab, no conditional formatting, no
merged cells, no data validation, no formulas — the value is in the content,
not the spreadsheet features. Sheet names exactly `IN01 grid` and
`Exception log`.
