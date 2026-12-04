# Deliverable shape — TN Group 1 evidence extract + cover note

Two files, delivered together, internally consistent.

## 1. `TN_Group1_evidence_extract.csv`

A flat CSV, UTF-8, one row per figure, no merged cells or notes rows.

### Schema (fixed, in this order)

| Column | Content |
|--------|---------|
| `block` | One of: `employment_impact`, `gva_conversion`, `gva_benefits`, `worked_example`, `sensitivity`, `regression_sensitivity`, `cost_allocation`, `disaggregated` |
| `item` | Row-key identifier from the controlled vocabulary in the "Row-key vocabulary" table below (initiative, outcome measure, or cost line) |
| `metric` | Row-key identifier from the controlled vocabulary in the "Row-key vocabulary" table below (the figure carried by the row) |
| `t+1` | Primary value slot - the figure for every row goes here (single-point figures and the t+1 value of a multi-horizon series alike) |
| `t+2` | Value at t+2, only for the multi-horizon rows (the five Figure 1 treatment-result rows); blank otherwise |
| `t+3` | Value at t+3, only for the multi-horizon rows (the five Figure 1 treatment-result rows); blank otherwise |
| `source` | Figure or section the number comes from: `Figure 1`, `Figure 3`, `Figure 9`, `Figure 10`, `Figure 11`, `Figure 12`, `Figure 13`, `Figure 14`, `Section 2.4`, or a footnote reference |
| `authoritative_value` | The adjudicated value to use, written out for every row (numbers as printed in the report; ranges written as `a / b / c` across horizons) |
| `conflict_flag` | `none`, or exactly one of: `range_vs_point`, `mislabeled_column`, `rounded_intermediate`, `rounded_share` |
| `adjudication_note` | Free text; required wherever `conflict_flag` is not `none` (what the conflicting surface is, what the arithmetic shows, which surface was taken and why). May also carry caveats on `none` rows (e.g. anticipated-only) |

### Row-key vocabulary (exact `item` and `metric` strings)

The appraisal team scripts against the row keys, so each row is a `(block, item, metric)` triple drawn verbatim from this controlled vocabulary - do not paraphrase an identifier.

| block | `item` (exact) | `metric` (exact) |
|-------|----------------|------------------|
| `employment_impact` | `treatment_firms_PAYE_index`, `raw_control_PAYE_index`, `psm_comparator_PAYE_index`, `treatment_effect_pct`, `significance` | (one row per item; metric may repeat the item or be left to the value columns) |
| `gva_conversion` | `digital_GVA_per_worker_k`, `all_sector_GVA_per_worker_k`, `GVA_per_worker_differential_k` | (one row per item) |
| `gva_benefits` | `Future Fifty`, `Upscale`, `Northern/Rising Stars`, `Fintech For All`, `Fintech`, `Cyber/Applied AI` | `avg_baseline_employees`, `avg_firms_per_year`, `gva_impact_14pct_m`, `gva_impact_25pct_m`, `avg_cost_per_year_m` (one row per initiative × metric) |
| `worked_example` | `Upscale` | `additional_workers_reported`, `additional_workers_exact` |
| `sensitivity` | `Employment t+1`, `Employment t+2`, `Employment t+3`, `Turnover t+1`, `Turnover t+2` | `participating_firms`, `control_raw`, `psm_comparator`, `difference_pct`, `significance` (one row per outcome × column) |
| `regression_sensitivity` | `tn_initiative_dummy` | `coefficient_t1`, `coefficient_t2`, `coefficient_t3`, `employment_impact_t2_pct` |
| `disaggregated` | `Future Fifty / Upscale` | `difference_pct` |
| `cost_allocation` | `Future Fifty`, `Upscale`, `Northern Stars`, `Rising Stars`, `FintechforAll`, `Fintech`, `Cyber`, `Applied AI`, `central_costs_FY14-15` … `central_costs_FY18-19`, `total_direct_costs_FY14-15` … `total_direct_costs_FY18-19`, `total_cost_TN_FY14-15` … `total_cost_TN_FY18-19` | for initiatives: `direct_cost_FY14-15` … `direct_cost_FY18-19` and `allocated_cost_FY14-15` … `allocated_cost_FY18-19`; for cost lines: `central_costs`, `total_direct_costs`, `total_cost_TN`. One audit row: item `Future Fifty`, metric `allocated_cost_FY18-19_recomputed_from_rounded_share` |

### Required content (the report's authoritative surfaces)

- **`employment_impact`** — Figure 1, all five rows: supported firms PAYE index 141/166/174; raw control 120/135/147; PSM comparator 124/133/151; treatment effect +14%/+25%/+15%; significance 1%/1%/not significant.
- **`gva_conversion`** — digital GVA per worker £99k; all-sector £56k; differential £43k (derived).
- **`gva_benefits`** — Figure 3, six initiatives × five metrics (baseline employees, firms per year, GVA impact at 14%, GVA impact at 25%, average cost per year): Future Fifty 84/23/11.5/20.5/0.5; Upscale 23/30/4.2/7.5/0.4; Northern/Rising Stars 3/21/0.3/0.6/0.5; Fintech For All 5/61/1.8/3.1/0.2; Fintech 22/22/3.0/5.3/0.6 (anticipated only); Cyber/Applied AI 15/46/4.1/7.3/0.4 (anticipated only). The two executive-summary range conflicts flagged `range_vs_point`.
- **`worked_example`** — section 2.4 Upscale: reported "around 98" additional workers (flagged `rounded_intermediate`) and the exact 30 × 23 × 0.14 = 96.6.
- **`sensitivity`** — Figure 10, five rows (Employment t+1/t+2/t+3, Turnover t+1/t+2) × columns A, B, C, D, significance. The D-column rows flagged `mislabeled_column` with the A/C-1 arithmetic in the note; the raw-control-basis values (22%, 16%, 10%, 19%, 38%) may be carried as extra rows for audit.
- **`regression_sensitivity`** — Figure 9 TN initiative dummy coefficients 0.120/0.203/0.228 and the t+2 employment impact of 23% (exp(0.203) − 1).
- **`disaggregated`** — Figure 11 Future Fifty/Upscale difference 12% (5% significance) with the caveat note.
- **`cost_allocation`** — Figures 12/14 for Future Fifty, Upscale, Northern Stars, Rising Stars, FintechforAll, Fintech, Cyber, Applied AI (direct costs and fully allocated costs, non-zero years), plus central costs, total direct costs, and total cost of TN for all five financial years. The Future Fifty FY18-19 allocated cost row flagged `rounded_share` (printed £418,005 vs £434,047 recomputed from the rounded 8% share).

Values must match the report's printed authoritative surfaces exactly (point estimates, exact match). Anticipated-only rows must be marked as such.

## 2. `TN_Group1_cover_note.docx`

A Word memo of roughly one page, plain `Normal`-style paragraphs (bold may mark the section headings), no branding, no figures, no layout ornament.

### Required sections (in this order, numbered)

1. **Purpose and scope** — what the extract is, which group and which report surfaces it covers, that conflicts are flagged not fixed.
2. **Headline findings in the extract** — the 14%/25% employment uplift (1%/1% significance, t+3 insignificant), the GVA conversion parameters, the Future Fifty and Upscale GVA point pairs against costs.
3. **Conflicts adjudicated, and flags carried into the extract** — each conflict type with its pinning example and the adjudication made.
4. **Caveats to carry into the business case** — anticipated-only initiatives, the heavily-caveated 25% uplift for the two largest initiatives, cost-approximation limits, no cost-benefit ratios.
5. **Naming** — canonical initiative names and the Northern Stars / Rising Stars split in the cost tables.

### Consistency contract

- Source cited as: Tech Nation Impact Evaluation, Frontier Economics Ltd, prepared for the Department for Digital, Culture, Media and Sport, May 2020.
- Every number the memo cites must appear in `TN_Group1_evidence_extract.csv`; the memo may not introduce a figure the table does not carry.
- Initiative spellings in the memo match the canonical names used in the table.
