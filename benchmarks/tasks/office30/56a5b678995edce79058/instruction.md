Subject: DMSS register + audit before Wednesday's review — both PDFs attached

Hi Priya,

Before you head into the 10.30 design review on Wednesday (19 January) with the
Local Authorities Workforce Development programme, I need the DMSS material turned
into something we can actually commission against. We've been quoting the
October 2010 DMSS review and its companion index in every meeting since the
Child Poverty Act duties landed, but nobody has ever normalised the index into a
clean register, and last week's draft business case carried a percentage straight
from the review that I don't think survives a recomputation. So this is yours to
get done before Tuesday: build the register, audit the review's own numbers
against it, and put a short memo on top.

Both source files are in the project folder — `01-DMSS_Final_report.pdf` (the
review: methods, Table 1, Figure 2, the LSCB survey findings, and the
recommendations in §8.1) and `02-DMSS-POVERTY_INDEX.pdf` (the companion index of
training courses and materials). The index is your working source; the review is
context and the thing you're auditing. Everything you put in the deliverables
comes from those two PDFs — no web lookups, no outside data. If a field is blank
in the index, record it as the literal string `not stated`; do not drop it and do
not fill it in from the review.

Three files, exactly these names, in the project folder:

1. `dmss_resource_register.json` — the normalised register. It carries all 26
   catalogued entries: the 16 training-course providers in section one (ATD Fourth
   World through Turn2Us) and the 10 resource organisations in section two
   (Barnardo's through Together for Children). Each entry records the index number
   and section, the organisation under one canonical name, every other name the
   two files use for the same organisation (as an alias list), the type of
   resource, the brief description, the web link and contact details as printed,
   and the remaining index fields — target audience, objectives, learning
   outcomes, length, sample programme, source of information — each either the
   index's text or `not stated`. Every section-one entry also gets a
   `figure2_tier` (one of `universal`, `targeted`, `specialist`) with a one-line
   rationale for the call. The top level also carries a `canonical_organisations`
   roster (name, aliases, which entries map to it), a `tier_counts` object, the
   `underserved_tier` you infer from the mapping with a short rationale, and an
   `audit` block holding the discrepancy, verified, structural and reconciliation
   notes.

2. `dmss_findings_memo.md` — a short memo (roughly a page and a half) with the
   headings, in this order: Purpose; Scope and method; Entity reconciliation;
   Tier mapping and the gap; Discrepancies found in the review; Authority rules;
   Limitations.

3. `audit_dmss.py` — a small script that recomputes the review's figures and
   sanity-checks the register's structure, printing one PASS/FAIL line per check
   and exiting non-zero if anything fails. It must run clean against your
   register with no arguments beyond its own location.

The reconciliation is where I want your judgement. The same organisations turn up
under different names across the two files — ATD Fourth World / ATD 4th World,
Child Poverty Action Group / CPAG (and CPAG appears in *both* sections of the
index, once as a training course and once as a resource organisation — decide how
you represent that), C4EO / Centre for Excellence and Outcomes, I&DeA / IDeA /
Improvement and Development Agency, Turn2us / Turn2Us, NEA / National Energy
Action, Daycare Trust / Day Care Trust / DayCare Trust. Collapse each to one
canonical name, record the variants as aliases, and state in the memo which
surface you treated as authoritative and why.

For the tier mapping, use the universal / targeted / specialist framework from
the review's Figure 2. Heads-up: Figures 1 and 2 are graphics-only in the PDF, so
you'll be reconstructing the tier definitions from the prose around section 4.4
and the figure caption — that's expected, and the definitions you use should be
visible in the memo. Map each of the 16 section-one courses to exactly one tier,
then say which tier the register exposes as underserved and why. That inference
is the part I'll actually be reading.

For the audit, recompute rather than trust, and report every percentage to one
decimal place with the nearest whole number in brackets. The figures I want
checked: the LSCB brochure sample in §5.2.3 (twelve of the 21 brochures provided
mostly one-day substance-misuse courses; nine had none — the review gives
percentages for both); the e-survey respondent breakdown in §5.1 (33 answered
'no' to everything, 5 said poverty was covered in course content, 4 reported more
specific integration — set that against the stated total of 41 replies); the
response rate in the methods section (41 replies out of 118 training managers);
and the reference counts in Table 1. One more thing I noticed on a proofing pass:
verify the review's top-level section numbering is actually contiguous before
anything in the business case cites it — the draft already references a "section
6", so if the review doesn't have one, log that as a structural note.

The register has to be machine-checkable — the JSON is what our data team will
load, so keep the schema exactly as I've described it and don't invent extra
fields. When you're done, run `audit_dmss.py` against the register and make sure
every check passes before you send it over. I'll want the three files by end of
day tomorrow (Tuesday) so I can get them into the review pack before the 10.30.

— Dan
