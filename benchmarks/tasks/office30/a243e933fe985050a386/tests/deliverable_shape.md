# Deliverable shape

Two files, both derived from `01-hort-report-30jul15.pdf` alone (the companion
metadata is out of scope). The completed work is a small, dense, machine-readable
extract of the headline produce categories for the 2014 self-sufficiency and
supply review.

## File 1 — `hort_self_sufficiency_2014.xlsx`

A workbook with two sheets. Plain styling is fine (bold header row, header-row
freeze); no charts, no conditional formatting, no data validation.

### Sheet `headline_series`
Long form: one row per category-and-metric.

- **Columns (in order):** `category`, `metric`, `unit`, `2005`, `2006`, `2007`,
  `2008`, `2009`, `2010`, `2011`, `2012`, `2013`, `2014`,
  `pct_change_2013_2014`, `note`.
- **Rows (8):**
  | category | metric | unit |
  |---|---|---|
  | Vegetables | Farm-gate value | £ million |
  | Field vegetables | Farm-gate value | £ million |
  | Field vegetables | Production | thousand tonnes |
  | Protected vegetables | Farm-gate value | £ million |
  | Protected vegetables | Production | thousand tonnes |
  | Fruit | Farm-gate value | £ million |
  | Fruit | Production | thousand tonnes |
  | Ornamentals | Farm-gate value | £ million |
- **Value series:** the 2005–2014 series from the report's trend tables
  (field vegetables, protected vegetables, fruit, ornamentals) and the vegetables
  total from the Figure 1 chart (only 2013 and 2014 are available for the
  vegetables total; earlier years may be blank).
- **`pct_change_2013_2014`:** the worker's *recomputed* 2013→2014 percentage
  change from the series, rounded to one decimal place — not the report's
  printed "% Diff". Where it differs from the report, the `note` says so.
- **`unit`:** all production rows are `thousand tonnes` and all value rows are
  `£ million`. The field-vegetable production row is printed to one decimal in
  million tonnes (2.5 in 2014) and must be converted to 2,500 thousand tonnes;
  the fruit production row is mislabelled "Million tonnes" in the report but its
  values are already thousand tonnes (435 in 2014).

### Sheet `self_sufficiency_trade`
The self-sufficiency and 2014 trade figures, which live in the narrative
(pages 2 and 7), not in any table.

- **Columns (in order):** `category`, `indicator`, `value`, `unit`, `year`,
  `note`. All trade values are recorded in `£ million` (the report's trade table
  is in £ billion); self-sufficiency ratios are in `%`.
- **Must include (at minimum):**
  - Vegetables home production as % of total supply, 2014, and the recent peak
    with its year.
  - Fruit home production as % of total supply, 2014, and the recent peak with
    its year (the 1997/1998 reference points are welcome).
  - Carrots home production as % of total supply, 2014 (a value above 100 —
    a net exporter, not an error).
  - Tomatoes home production as % of total supply, 2014.
  - 2014 import and export values for vegetables, fruit and ornamentals.
  - The re-exported oranges-and-bananas fruit value (so the export caveat is
    carried in the data, not only in the notes).

## File 2 — `self_sufficiency_review_notes.docx`

A short plain-text memo (a handful of short sections / bullets is fine). Must
carry:

- A one-line statement of what the 2014 self-sufficiency picture shows for the
  headline categories (vegetables, fruit, and the carrot net-exporter exception).
- The data-quality issues: the fruit production unit mislabel, the three-way
  ornamentals value discrepancy (committed to the table value), the page-3
  "Figure: 2" numbering error, and the re-export caveat on the export column.
- An **explicit flag** that the definitions of "home production as a percentage
  of total supply", "farm-gate value" and "major/minor crop" are set out only in
  the companion metadata document (out of scope), so the dataset's labels are
  defined elsewhere and full interpretation of the ratios depends on that
  document.

## Cross-file consistency
Numbers in the workbook and the note must agree (e.g. the 2014 vegetables total,
the fruit production figure in thousand tonnes, the ornamentals value). The
re-export caveat and the out-of-scope-definitions flag must appear in the note.
