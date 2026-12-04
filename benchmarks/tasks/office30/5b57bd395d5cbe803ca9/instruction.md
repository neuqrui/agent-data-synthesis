Subject: Verify the van baseline before Thursday's recovery piece runs

Hi — the desk's transport recovery review is due to run Thursday, and it leans on
the Department for Transport's Final Van Statistics for April 2019 to March 2020
as the pre-pandemic baseline. Because that survey's fieldwork finished before the
lockdowns, it's the last full pre-Covid read we have on the van sector, so the
piece treats it as settled ground. Before it runs I need someone to confirm the
figures we're about to print actually hold against the primary release — not the
secondary coverage, the release itself.

Three files are on disk, all from the same DfT release:

- `van-statistics-2019-to-2020.pdf` — the 31-page statistical release: the
  narrative, the key findings, the survey methodology, and the "(Table: VANxxxx)"
  references that point at the data tables.
- `van-statistics-2019-to-2020.ods` — the companion workbook of the published
  data tables (sheets VAN0101 through VAN0603, plus an Index sheet). This is
  where the exact, unrounded figures live.
- `van-statistics-2019-to-2020-underlying-data.ods` — the underlying microdata:
  the per-van survey responses with their sample weights, plus the Guidance and
  Questions_and_Footnotes sheets that document the weighting and the coding.

The piece will make four claims, and I want each one checked against all three
layers:

1. **Keepership split.** "58% of vans are kept by businesses, 42% privately."
2. **The mileage gap.** "Business vans average around 17,500 miles a year
   against about 7,400 for private vans."
3. **The usage mix.** "The most common use is carrying equipment, tools and
   materials (54%), followed by delivery or collection of goods (16%) and
   private or domestic use (16%)."
4. **The fuel picture.** "Nearly all vans are diesel (around 97%), and ultra low
   emission vans are a small fraction of the fleet."

For each claim, work it down the layers. The narrative is where the rounding a
reader will see lives; the tables carry the exact numbers, and the PDF's
"(Table: VANxxxx)" labels are the join key to the workbook sheets — but the join
isn't clean in places (a couple of sheets carry a header that names a different
table number), so match on the table's content, not just the label. Then do the
spot-check in the microdata: the underlying sheet has a keepership weight and a
mileage weight per van, and the ownership answer is in the survey columns.
Summing the keepership weight by ownership should reproduce the published
keepership counts, and summing the mileage weight should reproduce the published
mileage. If it does, the figure is internally consistent across all three
layers; say so. If a claim doesn't hold, say what the data actually shows
instead.

The deliverable is a **verification memo**, saved as
`van_baseline_verification_memo.pdf`, 500 to 1,000 words, in Guardian style and
UK English. Our readers are the general public, not trade readers, so explain
the terms of art in passing — what keepership means, what an ultra low emission
van is, what a weighted estimate is — and don't present a survey estimate to
four decimal places.

Structure it as: a headline; a standfirst; one body section per claim, headed
**Business versus private keepership**, **The mileage gap**, **How vans are
used**, and **Fuel and ultra low emission vans**; a **Verification table** with
the columns *Claim*, *Narrative (PDF)*, *Table (exact)*, and *Microdata
spot-check*, one row per claim; and a closing **How to read this baseline**
section with the caveats.

On precision, hold the line: the prose uses the narrative's rounded figures, and
the verification table is where the exact table figures go. No full-precision
weighted estimates in the body. And the caveats section has to carry what a
general reader needs before they trust the baseline — that the fieldwork ran
April 2019 to March 2020 and finished before the pandemic; the response rates
(37% private, 41% business); that keepership is as the respondent declared it
rather than as the DVLA holds it; that small cells are suppressed in the tables;
and that the mileage total is based only on the keepers who declared it, so it
under-estimates true van mileage.

It goes to the data editor by end of day, so the memo should read as
verification, not opinion — it confirms or corrects the piece's claims, it
doesn't editorialise.
