# Deliverable shape — LNG station catalog DQ review pair

Two files, exact names, in the delivery directory.

## 1. `lng_station_pull.sql`

- **Format:** PostGIS SQL, plain text, `.sql`. Commented; comments are part
  of the deliverable (the non-obvious choices must be explained, not just
  asserted).
- **Target:** table `md_af_station` (Socrata view `p79m-kxb9` as registered
  in the routeops staging PostGIS); geometry column `the_geom`,
  `geometry(Point, 4326)`.
- **Filter:** `fuel_type_code = 'LNG'` **and** the two station ids,
  `id IN (43631, 63663)` as plain integers (no thousands separators).
- **Select:** the 23 populated fields per the field table below, with
  coordinates derived from the geometry via `ST_X(the_geom)` /
  `ST_Y(the_geom)` (or equivalent `ST_` usage on `the_geom`). The rounded
  `latitude`/`longitude` columns must not be the coordinate source.
- **Column naming:** every column referenced is a database field name from
  `01-columns.json` (`fieldName`), never a CSV display name.
- **Expected result:** exactly 2 rows — id 43631 (Flying J) and id 63663
  (Hagerstown), with coordinates -75.950653600285 / 39.626383199994 and
  -77.785912400376 / 39.629569700105.

## 2. `lng_station_lineage.md`

- **Format:** Markdown, `.md`.
- **Required sections (order not mandatory, all required):**
  1. **Field table — all 40 columns** from `01-columns.json`, in position
     order (1–40). Columns: position, display name, database field name,
     type (`point`/`number`/`date`/`text` as the dictionary states),
     populated Y/N for the two records, and a note where warranted.
     - Populated = Y for exactly 23 columns: `the_geom`, `objectid`,
       `fuel_type_code`, `station_name`, `street_address`,
       `intersection_directions`, `city`, `state`, `zip`, `station_phone`,
       `status_code`, `expected_date`, `groups_with_access_code`,
       `access_days_time`, `cards_accepted`, `geocode_status`, `latitude`,
       `longitude`, `date_last_confirmed`, `id`, `updated_at`,
       `owner_type_code`, `ng_vehicle_class`.
     - Populated = N for exactly 17 columns: `plus4`, `bd_blends`,
       `ng_fill_type_code`, `ng_psi`, `ev_level1_evse_num`,
       `ev_level2_evse_num`, `ev_dc_fast_count`, `ev_other_info`,
       `ev_network`, `ev_network_web`, `federal_agency_id`,
       `federal_agency_name`, `open_date`, `hydrogen_status_link`,
       `lpg_primary`, `e85_blender_pump`, `ev_connector_types`.
  2. **Field-set lineage:** the XML carries 23 of the 40 columns and drops
     exactly the 17 all-null columns above; this is stated as a Socrata
     export artifact (null columns omitted), not a schema change; the
     display-name ↔ field-name mapping is attributed to the dictionary; a
     per-field authoritative-source decision is recorded (dictionary =
     schema of record; XML = only source of `_id`/`_uuid` row identifiers
     and the field-name-keyed values of `updated_at`, `owner_type_code`,
     `ng_vehicle_class`; CSV = only place the 17 null columns exist).
  3. **Date normalization:** one committed canonical form; the mapping for
     `expected_date` (43631: CSV "2016 Dec 15 12:00:00 AM" / XML epoch
     1481760000 / dict ISO 2016-12-15T00:00:00.000Z → 2016-12-15; 63663:
     "2016 Jun 15 12:00:00 AM" / 1465948800 / 2016-06-15T00:00:00.000Z →
     2016-06-15), `date_last_confirmed` (both rows: "2016 Jan 07 12:00:00
     AM" / 1452124800 / 2016-01-07T00:00:00.000Z → 2016-01-07), and
     `updated_at` (43631: 2016-06-20 18:39:01 UTC; 63663: 2016-01-13
     18:01:03 UTC). Epoch values are seconds since the Unix epoch, UTC.
  4. **Coded values:** `status_code` P = planned/not yet operational;
     `owner_type_code` P = private; `ng_vehicle_class` HD = heavy-duty;
     `geocode_status` 200-8 = coordinate accuracy level; `cards_accepted`
     is a space-separated token list (13 tokens for 43631, 1 for 63663).
  5. **Row identifiers:** both records' `_id` (row-75ev.x5sw.aryr for
     43631, row-wm2n.vgcg.iyit for 63663), `_uuid`
     (00000000-0000-0000-8408-17538CD1B2D3 /
     00000000-0000-0000-A59D-530836421580), `_position` (0 / 1), and
     `objectid` (2 / 1), with the ordering discrepancy between export row
     order, objectid order, and the dictionary's `top`-list order noted.
  6. **How to run:** tool (psql with PostGIS), endpoint/file (table
     `md_af_station`, file `lng_station_pull.sql`), the exact command, and
     the expected row count (2).
- **Known-quirk handling (judgment, must be stated):** CSV station IDs are
  comma-formatted ("43,631", "63,663") vs plain integers elsewhere; the
  Hagerstown name carries a double space ("Pilot  #179"); the 17 null
  columns are a coverage artifact, not missing data.
- **Fidelity:** every value in the document must be traceable to one of the
  three reference files; no invented values.
