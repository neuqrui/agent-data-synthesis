# Pre-publication verification — PESA 2025 Chapter 5 clean extraction

**From:** R. Okafor, Head of Parliamentary Affairs
**To:** J. Whitfield
**Date:** Wednesday, 2 December 2026
**Re:** PESA 2025 (CP 1363) Chapter 5 — clean, machine-checkable extraction for the press office

Jules —

The press office is verifying the PESA figures before they go out, and the
Chapter 5 tables are the ones a journalist will actually quote from, so I want
a clean, machine-checkable extraction of the whole chapter in my inbox by end of
day. The file is the published workbook `PESA_2025_CP_Chapter_5_tables.xlsx` —
Command Paper 1363, July 2025 — the canonical citation source for the 2024-25
outturn, with the five-year history back to 2020-21. It's not a draft and not a
working file; it's the thing we cite, so the extraction has to be exact.

What I need is all eight data sheets — 5_1, 5_1a, 5_1b, 5_2, 5_3, 5_4, 5_5 and
5_6 — folded into one internally consistent dataset as a CSV, plus a
data-dictionary note, plus a short briefing note I can hand to the director.
Not an analysis — a verification. The discipline for this job is to carry the
published figures exactly as printed. Where the source doesn't reconcile, we log
it; we do not fix it, average it, or round the split sheets to make them agree,
because the citable numbers are the ones that appear in the tables.

It's a standard Excel workbook, so pull the figures out with a script rather
than retyping them by hand — with nearly two thousand numbers across the whole
chapter I don't want a transcription error sneaking in. Read it cell by cell,
keep the row and column labels with each figure, and leave the workbook untouched.

A few things you'll hit that are worth flagging deliberately rather than
"correcting":

- The current/capital split is load-bearing. 5_1a (current) and 5_1b (capital)
  are the split of 5_1 (total), and the chapter's headline identity is that
  5_1a + 5_1b = 5_1. It does not reconcile to the penny in every cell, and that
  is expected. Carry each sheet as printed and put the gaps in the discrepancy
  log in the data dictionary — count how many cells are off and by how much, and
  name the departmental rows affected. Do not touch the figures.
- There is a sheet in the workbook that is not published statistical content.
  It is internal checking material. Exclude it from the clean dataset, but do not
  drop it silently — report it in the data dictionary as a known anomaly, with
  the specific defects named, so a reader knows it was seen and set aside on
  purpose.
- In 5_2 the ten top-level function rows are printed blank; their values are the
  sums of the numbered sub-rows beneath them. Reconstruct them and flag them as
  reconstructed in the CSV, not as missing.
- The "of which" columns in 5_1 / 5_1a / 5_1b are nested subsets of their parent
  function, not additive siblings — summing all the columns would double-count.
  The unit stamp also varies between sheets ("£ million" and "£million");
  everything is £ million either way.
- The footnotes carry comparability caveats (the defence COFOG-vs-NATO point
  foremost) that the briefing note must reproduce, because a five-year trend
  quoted without them is wrong.

Deliverables, exact names:

1. `pesa_ch5_clean_extract.csv` — long format, one row per figure, columns
   `source_sheet, row_label, column_label, value, value_status`. Every figure
   traceable to a named sheet and row/column; `value_status` is `printed` or
   `reconstructed`.
2. `pesa_ch5_data_dictionary.md` — the CSV schema, the provenance convention,
   the discrepancy log (the split gaps, the negative netting entries, the
   excluded QA sheet), and the comparability caveats.
3. `pesa_ch5_briefing_note.md` — short, executive register, sections "What was
   done", "Headline 2024-25 position", "Source anomalies a reader should know
   about". The headline position is total expenditure on services, public sector
   debt interest, and subsidies to private sector companies, with the 2024-25
   figure and the 2020-21 comparison for the two trend lines.

The press office runs a second pair of eyes over everything before it goes out,
so make it reproducible: a checker should be able to take your CSV, your
dictionary and the source workbook and confirm every number and every logged
discrepancy. End of day, thanks.

— R.
