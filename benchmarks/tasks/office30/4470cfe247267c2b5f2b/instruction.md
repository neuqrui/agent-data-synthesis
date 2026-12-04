Subject: IN01 for Halcyon Field Equipment — grid by end of day, filing tomorrow

Hi — the board approved the registration structure last week (the mandate memo
is dated 24 November) and the filing goes in tomorrow, 2 December, so I need
the IN01 built out before I go through it for the post. You've got the whole package on disk: the IN01 v13.0 (08/26) main form
(`01-IN01_v13.0-FINAL.pdf`), the continuation pages zip
(`02-IN01_continuation_pages.zip` — I've also unzipped it into the
`IN01 continuation pages` folder), and my mandate memo
(`Halcyon_Field_Equipment_IN01_mandate_24Nov26.docx`). The memo is the single source
for every value — names, addresses, DOBs, personal codes, the guarantee amount, the
PSC position — and the form itself is the protocol: the section letters, the
tick-box wording, the public-record markings all come off the form, not off me.

One thing I'll save you from finding yourself: the board minute, as minuted,
resolves that the company "be re-registered as a public limited company in
accordance with section 85 of the Companies Act 2006". That resolution was
drafted against an earlier version of the project and doesn't fit what we're
actually filing: a company limited by guarantee has no share capital, so a
section 85 re-registration doesn't apply to it, and the form in hand is the
section 9 IN01 — an application to register a new company. The structure
actually agreed, and everything in the memo is built on it, is a **private
company limited by guarantee**. I've flagged it in the memo too. Don't force a
tick-box to fit the minute; if anything on the form can't be completed
consistently with a guarantee company, that's an exception, and it goes in the
log.

Build the workbook as **`Halcyon_IN01_grid_2Dec26.xlsx`** with two tabs. Build
it properly as an .xlsx — a spreadsheet library (openpyxl is fine) beats
hand-rolling the XML — and keep it plain: a bold header row per tab, no
conditional formatting, no merged cells, no formulas.

**Tab 1, "IN01 grid"**, mirrors the form section by section as a flat table with
these columns: `Section`, `Field ref`, `Field`, `Value`, `Public record`, `Notes`.
One row per field. `Field ref` is the form's own reference — `A1`, `A4`,
`D1 (Director 2)`, `I8`, `G1 (Subscriber 1)`, `P1` — so the grid can be checked
against the form at a glance; the instance qualifier is only for sections that
repeat (each director, each subscriber), so `I7` and `I9` stay bare. A few
conventions so the grid is checkable at a glance:

- Tick-boxes: "Ticked" for the box that's on, "Not ticked" for the ones that
  aren't; where a section is deliberately not completed, say "Not completed"
  rather than leaving the row out.
- D6/I6: where the name matches the verified name, "Matches verified name";
  where it doesn't, "Does not match — <the reason you ticked>".
- A8: "Option 1 — Private limited by guarantee" (the box you tick under
  Option 1).
- Dates: carry them exactly as the mandate gives them — "03/1974" at D1,
  "14 March 1974" at D3.
- Addresses: one cell, comma-separated, ending with the country — e.g. the
  registered office is "4 Faskine Court, 11 Faskine Road, Glasgow, G12 8QT,
  United Kingdom".
- The guaranteed amount: "GBP 100", as the mandate gives it.
- End the grid with a `Filing` section with `Field ref` "Where to send",
  "Fee" and "Filing date" — the post address is
  "Companies House, Crown Way, Cardiff, CF14 3UZ", the fee "GBP 76", the
  filing date "2 December 2026".

`Public record` is Yes or No: the form marks which pages and fields don't
appear on the public record, and the split you'll be applying is that usual
residential addresses (D4/I4), the day of the date of birth (D3/I3), identity
verification details including the personal codes (D5/I5), and the registered
email (A10) are **No**; everything else is Yes.

What needs to be in there: all of Part 1 (A1–A10); the three directors' full
D1–D6 blocks — the first two fit on the main form, the third director's block
is the one that spills onto the `sec-d` continuation page, so carry the
service address, the DOB split and the personal code across that break without
smearing anyone else's data onto it; Part 4 G1 with all three subscribers and
their guaranteed amounts; Part 5 (H1, I1–I6, and the control sections); L1,
M1, N1; P1 with every subscriber authenticating the statement of compliance;
and the presenter block plus where the form actually gets posted.

The routing decisions the form makes for you, and where it doesn't:

- A4 is "Private limited by guarantee", so **Part 3 (F1–F3) is not completed at
  all** — there's no share capital — and Part 4 G1 is completed instead. No
  statement of capital, no initial shareholdings.
- A3 (exemption from the "Limited" ending) is only available to private companies
  limited by guarantee that meet the stated conditions — check A4 against A3
  before you tick it, and the same check applies to the A8 model-articles box you
  tick under Option 1.
- The PSC's control runs through the firm **Halcyon Partnerships** — the memo's
  PSC section has the facts of the control, and the form's firm-based section
  (I8) is where it goes, not the direct boxes (I7) and not the trust section
  (I9). The catch the form never makes for you: a guarantee company has no
  issued shares, so none of the members' percentage bands is tickable. Work out
  which remaining I8 box the memo's facts support and record the firm and the
  box in the grid — a bare "I8 ticked" is not enough.
- A6 is Scotland and A7 is the Glasgow address, but the form's "Where to send"
  panel is unambiguous: all documents go to the main office in Cardiff
  (Crown Way, CF14 3UZ), not to a Scottish office. Record the post address in the
  grid.
- Director 2's submitted name (IAN MACRAE) doesn't match his verified name (Ian
  MacRae) — enter the name as the memo gives it and tick the D6 reason
  "Preferred name"; the PSC is the same person, so I6 carries the same position.
  Keep the two consistent.
- The PSC's personal code is **not** in the memo and wasn't shared with us. Leave
  the I5 code field blank — do not invent an 11-character code, and do not reuse
  one of the directors'. The I5 verification box still gets ticked; he has
  verified under s1110A.

**Tab 2, "Exception log"**, is where the work happens: one row per field where a
source value was missing, where sources conflicted, or where a judgment call was
needed, with the resolution. Columns: `Exception ID`, `Section`, `Field`,
`Issue type`, `Details`, `Resolution`. The minute-vs-structure conflict is the
first one in; the missing PSC code, the name mismatch, the A3/A8 eligibility
checks, the I8 control-box routing, and the Cardiff post address are the
others. Build it as you go — I'd rather see the log grow alongside the grid
than have it bolted on at the end.

So the grid doubles as the envelope check — fee, post address and filing date
all in one place. Send it back when it's done and I'll do the pass before it's
posted.

Morag
