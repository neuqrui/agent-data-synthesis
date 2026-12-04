# Deliverable shape — DMSS register, audit script and findings memo

The completed work is **three files** in the project folder, with exactly these
names. All content is drawn from the two source PDFs only.

## 1. `dmss_resource_register.json`

A single JSON object. Top-level keys:

- `title` (string) — a short title for the register.
- `sources` (array of strings) — the two source filenames.
- `conventions` (object) — states the `not stated` convention, the canonical-name
  rule, and the Figure 2 tier rule.
- `entries` (array of **26** objects) — 16 with `"section": "one"`, 10 with
  `"section": "two"`.
- `canonical_organisations` (array of objects) — the merged roster: one object per
  distinct organisation, each `{name, aliases, entries}` where `entries` lists the
  `entry_id`s that map to it. 24 canonical organisations for the 26 entries
  (CPAG and Child Poverty Solutions Wales each appear in both sections).
- `tier_counts` (object) — `{"universal": <n>, "targeted": <n>, "specialist": <n>}`
  over the 16 section-one entries; the three values sum to 16.
- `underserved_tier` (string) — one of `universal` / `targeted` / `specialist`.
- `underserved_rationale` (string) — why that tier is the gap.
- `audit` (object) — with `discrepancies`, `verified`, `structural_notes` and
  `reconciliation_notes` (arrays of note objects).

Each **entry** object has these fields (section-one entries carry the two tier
fields; section-two entries omit them):

| field | type | notes |
|---|---|---|
| `entry_id` | string | `s1-01` … `s1-16`, `s2-01` … `s2-10` |
| `section` | string | `one` or `two` |
| `index_number` | int | the index's own numbering within the section |
| `organisation` | string | canonical name |
| `aliases` | array of strings | other surface names for the same organisation (may be empty) |
| `resource_type` | string | the index's "Type of resource" |
| `brief_description` | string | the index's brief description |
| `web_link` | string | as printed, or `not stated` |
| `contact_details` | string | as printed, or `not stated` |
| `target_audience` | string | index text or `not stated` |
| `objectives` | string | index text or `not stated` |
| `learning_outcomes` | string | index text or `not stated` |
| `length` | string | index text or `not stated` |
| `sample_programme` | string | index text or `not stated` |
| `source_of_information` | string | index text or `not stated` |
| `figure2_tier` | string | **section one only**: `universal` / `targeted` / `specialist` |
| `tier_rationale` | string | **section one only**: one-line justification |

Gaps in the index are the literal string `not stated` — never an empty string and
never invented.

## 2. `dmss_findings_memo.md`

A Markdown memo with these headings, in this order:

1. `Purpose`
2. `Scope and method`
3. `Entity reconciliation`
4. `Tier mapping and the gap`
5. `Discrepancies found in the review`
6. `Authority rules`
7. `Limitations`

It must name the reconciled entities (ATD Fourth World / ATD 4th World; CPAG;
C4EO / Centre for Excellence and Outcomes; I&DeA / IDeA / Improvement and
Development Agency; Turn2us / Turn2Us; NEA / National Energy Action; Daycare
Trust variants), state the tier counts and the underserved tier, list the three
recomputed discrepancies with their corrected values, and record the authority
rules applied to each conflict.

## 3. `audit_dmss.py`

A Python 3 script, runnable as `python3 audit_dmss.py` with no required
arguments, that:

- recomputes the review's figures (9/21 brochure share; 33+5+4 respondent sum
  vs 41; 41/118 response rate; Table 1 reference counts);
- checks the register structure (26 entries; 16 + 10 split; every section-one
  entry has a valid tier; `tier_counts` agree with the entries; no duplicate
  canonical names; CPAG under one canonical name; no empty fields);
- prints one `PASS`/`FAIL` line per check and exits `0` only if all pass.

It must run clean against the delivered `dmss_resource_register.json`.

## Cross-file consistency

- The `tier_counts` in the JSON, the counts stated in the memo, and the counts the
  script recomputes from the entries must all agree.
- The canonical names in the JSON roster, the entity list in the memo, and the
  alias handling must agree.
- The three discrepancy values (43%; 42 vs 41; 34.7%) must appear consistently in
  the JSON audit block, the memo, and the script.
