From: R. Hartley, Crops Statistics
To: [analyst]
Subject: Self-sufficiency extract from the 2014 hort release — needed Friday

Hi — the self-sufficiency and supply review is due to the European Commission
under the Regulation 543/2009 crop-statistics reporting and it lands on my desk
Friday. I've been stuck on the supply-chain modelling all week, so I'm borrowing
you for this one. I need a clean, machine-readable extract of the headline
produce categories pulled out of the 2014 horticulture statistics, and I need it
back by end of day Friday (11 September).

Work from the 8-page statistical report on your drive —
`01-hort-report-30jul15.pdf`. That is the only source for this. The companion
14-page metadata document sits next to it, but it's out of scope here — don't
open it, and don't try to pull definitions from it. I know that leaves some of
the labels undefined; that's fine and it's something you'll want to flag (more
below).

The extract covers the headline categories — vegetables (with the field and
protected sub-components), fruit, and ornamentals — plus the 2014 trade values.
Not the ~50 individual crops; I've got a separate pull for those. The whole
point of the review is where UK home production stands against total supply and
how import exposure is moving, so build it as two sheets in one workbook,
`hort_self_sufficiency_2014.xlsx`:

Sheet 1, `headline_series`, one row per category-and-metric (so vegetables,
field vegetables, protected vegetables, fruit and ornamentals each get a value
row, and field/protected/fruit also get a production row). Columns: `category`,
`metric`, `unit`, then one column per year 2005 through 2014, then
`pct_change_2013_2014`, then a `note`. In the `metric` column, use "Farm-gate
value" for the value rows and "Production" for the production rows; in the
`unit` column, "£ million" for the value rows and "thousand tonnes" for the
production rows. The value series come from the trend
tables (the field-vegetable, protected-vegetable, fruit and ornamental tables)
and the vegetables total from the Figure 1 bar chart on page 1. The 2014 values
should tie: field plus protected should equal the vegetables total.

Here's the bit that matters: the report prints a "% Diff" column next to each
series, and I do not want you to copy it. Recompute the 2013-to-2014 change from
the series yourself and put your figure in `pct_change_2013_2014`, rounded to one
decimal place. Where your recomputation matches the report, leave the report's
figure; where it differs, keep your recomputed number and say so in the `note`
column. The series are rounded to the nearest whole figure, so I expect a few
small differences — that's the point of re-deriving it, not a reason to force a
match.

Sheet 2, `self_sufficiency_trade`. These figures are not in any table — they're
in the narrative on pages 2 and 7, so this is real extraction. Capture, for each
headline category: home production as a percentage of total supply for 2014, the
recent peak (and year), the 2014 import and export values, and the carrot and
tomato self-sufficiency figures. Columns: `category`, `indicator`, `value`,
`unit`, `year`, `note`. Put all trade values in `£ million` (the report's trade
table is in £ billion — convert it). Two things to get right on this sheet.
First, the carrot figure is above 100% because the UK is a net exporter of
carrots — that is a legitimate value, do not cap it at 100 or "correct" it.
Second, the export values include re-exports (much of the UK fruit export value
is re-exported oranges and bananas), so put that caveat in the relevant `note`s
— a self-sufficiency reader will otherwise over-read the export column.

Units are where this one bites. Record every production figure in thousand
tonnes. The field-vegetable production row is printed to one decimal in million
tonnes (2.5 in 2014) — that is 2,500 thousand tonnes, so convert it; the
protected-vegetable row is already in thousand tonnes. The fruit production row
is labelled "Million tonnes" in the report, but the values are thousand tonnes —
435 thousand tonnes in 2014, which is the figure that lines up with the £616m
narrative. Record it as thousand tonnes, and note the label error. Same care
with the ornamentals value,
which the report states three ways (around £1.17bn in the key points, £1.2bn on
page 6, and £1,166m in the table) — commit to the precise table value and note
the discrepancy. And mind the figure numbering: the page-3 heading reads
"Figure: 2" but it's the field-vegetable trend, duplicating the page-2 number.
Key your rows by category, not by figure number.

Alongside the workbook, a short note — `self_sufficiency_review_notes.docx` —
with a few sentences on what the self-sufficiency picture looks like for 2014,
the data-quality issues above, and — because the metadata is out of scope — an
explicit flag that the definitions of "home production as a percentage of total
supply", "farm-gate value" and "major/minor crop" live in the companion metadata
document and that full interpretation of the ratios depends on it. That flag is
part of the deliverable, not a defect.

Send both files back when they're done. If you hit something in the report that
doesn't reconcile, don't paper over it — tell me what you found.

R
