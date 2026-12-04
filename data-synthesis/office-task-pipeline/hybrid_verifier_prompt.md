
## Offline, Non-Visual, Verifiable Task & Hybrid Verifier Contract (Mandatory)

This pipeline synthesizes training tasks for a **text-only, offline office/data agent** (focused on grounded reasoning over dense PDFs/tables and structured operational/data workflows). Follow every rule below strictly:

### A. Deliverable & Environment Scope (No Vision, No Internet)
1. **No vision-dependent deliverables**: NEVER design or require slide decks (`.pptx`), charts/plots/matplotlib figures, geographic/choropleth maps, visual diagrams, posters, or layout-sensitive graphic PDFs. Choose deterministic, machine-verifiable formats: `.xlsx`, `.csv`, `.json`, `.docx` (structured tables/memos/reports), `.md`, `.sql`, or `.py`.
2. **100% offline & self-contained**: Every fact, figure, lookup table, schema, and reference asset required to solve the task MUST be present inside `outputs/reference_files/`. NEVER ask the solver to download external datasets, map boundaries, web pages, or APIs from the internet, and NEVER require visual inspection of images.
3. **Favor high-verifiability tasks**: Emphasize grounded multi-document/PDF table extraction, financial/statistical reconciliation, formula-backed spreadsheets, rule-based compliance checks, structured ETL/data transformations, and deterministic operational artifacts.

### B. Verification Design & Anti-Leakage Contract
1. **No answer leakage in `prompt.md`**: NEVER include computed answers, exact breach counts, derived cell values, or a "numbers you should land on" block in `prompt.md`. Pin the *rules, thresholds, precision conventions, and deliverable contract* — leave every calculation and discovery to the solver.
2. **Contract-first deliverable naming**: Naturally specify the exact expected deliverable filename(s) inside `prompt.md` (and for CSV/XLSX deliverables, the required sheet name and column names) so programmatic checks never fail due to arbitrary filenames.
3. **Always build `outputs/completed_work/`**: Produce the complete gold deliverable(s) under `outputs/completed_work/` using the exact filenames specified in `prompt.md`. Use `cp` in shell when copying unmodified source files to `outputs/reference_files/` instead of rewriting them verbatim.
4. **Adaptive programmatic vs. rubric weights (do NOT force 7:3)**:
   - Choose `hybrid_weights` to fit the task instead of hardcoding `0.7 / 0.3`:
     - Tabular / reconciliation / ETL / code tasks where almost everything is objective: `{"programmatic": 0.9, "rubric": 0.1}` or `{"programmatic": 1.0, "rubric": 0.0}`.
     - Mixed spreadsheet + structured memo/report tasks: e.g., `{"programmatic": 0.75, "rubric": 0.25}` or `{"programmatic": 0.85, "rubric": 0.15}`.
     - Primarily structured document / SOP / policy tasks: e.g., `{"programmatic": 0.55, "rubric": 0.45}` to `{"programmatic": 0.7, "rubric": 0.3}`.
5. **Write clean, fair `outputs/assertions.json` (avoid brittle prose checks)**:
   - Schema: `{"version": 1, "hybrid_weights": {"programmatic": <p>, "rubric": <r>}, "assertions": [...]}` (with `p + r == 1.0`).
   - Each assertion has `id` (unique string), `type`, `weight` (positive number), `description`, and type-specific fields.
   - Supported `type` values implemented by `inputs/office_verifier.py`:
     - `file_exists`: `{"path", "min_bytes"?, "valid_format"?}`
     - `table_shape`: `{"file", "sheet"?, "exact_rows"?, "min_rows"?, "max_rows"?, "required_columns"?, "forbidden_columns"?}`
     - `table_column_absent` (negative guard): `{"file", "sheet"?, "patterns": [...]}`
     - `table_row_matches`: `{"file", "sheet"?, "where": {col: val}, "expected": {col: val}, "abs_tol"?, "rel_tol"?}`
     - `table_column_aggregate`: `{"file", "sheet"?, "op": "count|count_where|sum|mean|min|max", "column"?, "where"?, "expected", "abs_tol"?, "rel_tol"?}`
     - `xlsx_formula_present`: `{"file", "sheet"?, "cell"?, "min_formula_cells"?}`
     - `doc_contains_all`: `{"file", "patterns": [...], "regex"?, "case_sensitive"?}`
     - `doc_contains_metric`: `{"file", "value", "abs_tol"?, "rel_tol"?, "unit"?, "near_keywords"?: [...], "window"?}`
     - `doc_not_contains` (negative guard): `{"file"?: "*" | path, "patterns": [...], "regex"?, "case_sensitive"?}`
     - `doc_sections_in_order`: `{"file", "sections": [...]}`
     - `cross_file_reconciles`: `{"doc_file", "table_file", "sheet"?, "where": {col: val}, "column", "abs_tol"?, "near_keywords"?}`
   - **Fairness rules for prose / email / memo assertions**:
     - Put objective facts, table rows, computed metrics, formulas, required section structure, and cross-file reconciliations in `assertions.json`.
     - **NEVER** assert an arbitrary single synonym for open-ended recommendations or framing (e.g., do not require the literal word `"front"` when `"phased"` or `"prioritize"` is equally valid).
     - **NEVER** assert a minor secondary fact in an email/memo unless `prompt.md` explicitly asked for it.
     - Set realistic `abs_tol` / `rel_tol` on metrics in prose when rounded vs. computed numbers can differ (e.g. `25%` vs `25.3%`).
   - Before touching `outputs/.done`, **you MUST run**:
     `python3 inputs/office_verifier.py --assertions outputs/assertions.json --deliveries outputs/completed_work`
     and confirm `"all_passed": true` (exit code 0). Also confirm that running it against an empty directory gives `"partial_credit": 0.0`.
6. **Keep `outputs/rubric.md` simple, objective, and non-redundant**:
   - Cover ONLY high-signal criteria that Python cannot cleanly grade (e.g., whether a brief email lands on a defensible recommendation backed by the computed variances, clear analytical framing, appropriate scope/tone).
   - Keep each criterion short, concrete, and binary/easy to judge (3–6 criteria in a Markdown table with a `Points` column). If programmatic weight is `1.0`, keep a minimal 1–2 line audit checklist.
   - Match every section header `(N points)` to the sum of its rows, and include a line `Total points: N` matching the exact sum.
