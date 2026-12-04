# Review rubric — LNG station catalog DQ review deliverable pair

Deliverables under review: `lng_station_pull.sql` and `lng_station_lineage.md`.
Machine-checkable specifics (file presence, field-table contents, decoded
dates, row identifiers, query filters) are graded programmatically; this
rubric grades the judgments a reviewer must make by reading.

## Judgment criteria

| # | Criterion | Points |
|---|---|---|
| 1 | The 17 all-null columns are characterized as a fuel-type coverage artifact of a broader schema (LNG stations carry no EVSE/biodiesel/CNG/LPG/E85 attributes), **not** as missing or corrupted data, and the document states populated coverage as 23 of 40. | 2 |
| 2 | The lineage section commits to an authoritative source per field and each decision is consistent with actual file coverage: dictionary for names/types/positions, XML as the only source of Socrata row identifiers and the only field-name-keyed values of `updated_at`/`owner_type_code`/`ng_vehicle_class`, CSV as the only place the null columns exist. No per-field claim contradicts what the files actually contain. | 3 |
| 3 | The date-normalization section commits to exactly one canonical form, states it explicitly, and the mapping is internally consistent — every epoch value, human-readable string, and ISO value for the same field decodes to the same canonical date, with no two sections of the document disagreeing. | 2 |
| 4 | The query's comments explain the two load-bearing choices — why columns are written as database field names rather than the CSV's display names, and why coordinates are derived from `the_geom` rather than the rounded `latitude`/`longitude` columns — rather than being generic or absent. | 2 |
| 5 | The two deliverables agree with each other: station names, IDs, dates, and coordinates cited in the SQL comments match the values in the Markdown document, and the double-space in the Hagerstown station name is carried forward verbatim (not silently "fixed") in at least one place where the name is quoted. | 2 |

## Penalties

| # | Penalty | Points |
|---|---|---|
| P1 | Any value in either deliverable that is fabricated — not present in `01-columns.json`, `02-export.csv`, or `03-query.xml` (invented card tokens, dates, coordinates, or row identifiers). | -2 |

Total points: 11
