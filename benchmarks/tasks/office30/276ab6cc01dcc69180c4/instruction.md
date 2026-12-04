From: R. Calloway <rcalloway@graniteridgefreight.com>
To: Fleet Systems Engineering
Subject: LNG station catalog — quarterly DQ review, needed before Monday's load

We're in the quarterly data-quality review for the alternative fuel station
catalog, and the RouteOps load of the LNG records is scheduled for Monday.
Before it goes in, ops wants a written answer to three questions: exactly
what the LNG records contain, where the three artifacts on your desk agree
and disagree, and how the records get pulled reproducibly. That's the pair
I need from you — a reference query and the document that goes with it.
This takes your week; the other RouteOps tickets slide.

You have three files from the Maryland open-data release, view p79m-kxb9 on
opendata.maryland.gov, which the steward keeps as the source for the LNG
subset:

- `01-columns.json` — the view's /columns.json metadata response. Forty
  column definitions: display name, database field name, type, position, and
  cached value statistics.
- `02-export.csv` — the two LNG station records, 40 columns, and the header
  is keyed by the **display names** ("Station ID", "Alternative Fuel Type",
  "CNG PSI Pressures" ...).
- `03-query.xml` — the same two records, but keyed by **database field
  names** (`id`, `fuel_type_code`, `ng_psi`), and it does not carry every
  column the CSV has. It also carries the Socrata row metadata (`_id`,
  `_uuid`, `_position`, `_address`) that the CSV doesn't.

The records in scope are exactly two, and I want the work targeted at them
by station id: **43631** (Clean Energy - Northeast Flying J #784, Northeast,
MD) and **63663** (Clean Energy - Hagerstown Pilot #179, Hagerstown, MD).
Both are fuel type **LNG**.

**The query.** Deliver `lng_station_pull.sql` — PostGIS SQL against the
registered table `md_af_station` (the view as it lands in our routeops
staging PostGIS; `the_geom` is a geometry(Point, 4326) column). It must
filter on `fuel_type_code = 'LNG'` and the two station ids above, select the
populated fields, and get coordinates off the geometry with `ST_` functions
— `the_geom` holds the full-precision WKT points while the
`latitude`/`longitude` columns are rounded to 7 decimals, and the router
must not read the rounded pair. Write every column in the query as its
database field name; the CSV headers are display names and a query written
against them will look right and fail. Comment the non-obvious bits.

**The document.** Deliver `lng_station_lineage.md` — a Markdown data
dictionary and lineage note that a colleague can trust to re-pull these two
records a year from now, when the exports have been regenerated and the
field sets may have shifted again. It needs to cover, at minimum:

1. A field table for **all 40 columns** from the dictionary — position,
   display name, database field name, type, populated Y/N for these two
   records, and a short note where one is warranted. The dictionary is the
   schema of record; the populated column is where you verify against the
   exports.
2. A lineage section on the field-set difference between the CSV and the XML:
   exactly which columns the XML drops, why, and which file is the only
   source for which field. Where the files could disagree on a value, commit
   to an authoritative source per field and record the decision — the files
   don't say it for you.
3. Date normalization. The same dates sit in three encodings across the
   three files (human-readable in the CSV, epoch seconds in the XML, ISO in
   the dictionary). Commit to one canonical form, state it, and show the
   mapping for every date field in the two records.
4. Interpretation of the coded values a downstream reader will hit —
   `status_code`, `owner_type_code`, `ng_vehicle_class`, `geocode_status`,
   and how `cards_accepted` is actually structured.
5. The row identifiers for both records (`_id`, `_uuid`, and what
   `objectid`/`_position` do), including any ordering discrepancies you find
   between the export rows, the objectids, and the dictionary's value lists.
6. How to run the query: the tool, the endpoint or file, the exact command,
   and the expected row count. Three steps is plenty.

Two known quirks so you don't burn an hour on them: the CSV renders the
station ids with thousands separators, and the Hagerstown station name has
a double space in it. How you handle each — and what the columns that come back empty in these
records actually mean — is your call, but the document has to say, because
the load job will inherit whatever you decide.

File names as given: `lng_station_pull.sql` and `lng_station_lineage.md`.
Send them over by Thursday end of day; the steward files the pair for
lineage, and ops reads the document, not the email.

— R.
