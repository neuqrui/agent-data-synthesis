Subject: Q4 2015 milk utilisation window for the dairy dashboard

Hi Sam,

The December release of DEFRA's milk utilisation series landed on 11 February, so we now have the
whole Q4 2015 window (October, November, December) in hand and I need the Q4 block loaded into the
milk-market time-series database before we rebuild the dashboard on Friday. I've pulled the three
monthly notices into the shared folder:

- 02-milkutil-statsnotice-10dec15.pdf  — October 2015 (published 10 Dec 2015)
- 01-milkutil-statsnotice-14jan16.pdf  — November 2015 (published 14 Jan 2016)
- 03-milkutil-statsnotice-11feb16.pdf  — December 2015 (published 11 Feb 2016)

Two things off this, both in before the Friday rebuild.

First, the table. The database wants a clean month × product × milk-type table for the window, in
long form — one row per month-and-product, with columns exactly named **Month, Product, Total,
Whole milk, Skim milk, Cream** (use `Oct 2015`, `Nov 2015` and `Dec 2015` for the Month values; all
figures in '000 litres; put the unit in the sheet title, not in the headers), plus whatever metric
columns you think the dashboard needs — a month-on-month change and a note on which figures are
current would both be useful. Carry the full matrix from Table 1 of
each notice, including the cheese sub-rows (Cheddar, other long life territorials, Cheshire, other
short life territorials, blue vein, other cheese) and the cream fat bands (48% and over, 29% to 48%,
under 29%), and carry the suppression markers (.., -, (d), (e)) and the blank cells exactly as
published rather than dropping or inventing them — note the cheese sub-rows report only their
whole-milk figure, and the Cheshire row is suppressed in October and November but published in
December. One sheet, saved as **milk_utilisation_q4_2015_table.xlsx**.

Second, the memo. Before this goes into the database I want a short market commentary that answers
the question we keep getting asked: **was the November dip broad-based or product-specific?** Write
it as a Word document, **milk_utilisation_q4_2015_memo.docx**, with the table embedded as support. Write it the way this series is actually read — the liquid-to-cheese rotation is the story
of the window, and the audience is the one the notices name (AHDB DairyCo, Dairy UK, the British
Cheese Board, and the EU Commission under Council Directive 96/16/EC) — not as a neutral
restatement of the headline percentages.

A few things I'd want handled explicitly, because the three notices don't all line up: the December
release says it revised October and November (Q4 actuals replacing estimates), so say which figures
are current and make sure the December month-on-month is consistent with that choice; the notices'
own totals don't always tie to the sum of the product rows (note c) — treat that as rounding, not an
error; and the year-on-year percentages in the headlines reference November and December 2014, which
we don't have, so say so rather than carrying them as verified. Rest the numbers on Table 1 wherever
you can — the page-1 pie charts don't reconcile with the table.

You know this series better than I do, so the schema, the metrics and the exact shape of the
commentary are yours to call. I just need the question answered with the data behind it, and the
caveats documented so whoever reads the database entry later knows what they're looking at.

Can you have both to me by end of day Thursday?

Priya Raman
Team Lead, Dairy & Milk Markets Unit
