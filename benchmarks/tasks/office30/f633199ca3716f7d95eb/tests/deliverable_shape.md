# Deliverable shape — `Felixstowe_container_audit_2011.xlsx`

A single Excel workbook, four sheets, in this order. No charts, no maps, no narrative deck.
Every figure must trace to a named source cell. The workbook is loadable and machine-checkable.

## Sheet 1 — `Tie-out`

One row per checked figure. Header row exactly:

`Ref | Claim checked | Release ref | Source table(s) | Source cell / row | Units | Published value | Recomputed value | Delta | Tolerance | Verdict | Note`

- **Delta** is a live formula (`=Recomputed-Published`), not a typed value.
- **Verdict** ∈ {PASS, FAIL, FINDING, EXTRACT}.
- **Tolerance** is the release's rounding step for that figure's precision (whole Mt → 0.5 Mt;
  one-decimal Mt → 0.05 Mt; nearest million units → 50k; nearest thousand units → 0.5k; a
  percentage → 0.5 point).

The log must contain, at minimum, these rows (the recomputed values are what a correct tie-out
produces from the source tables; the published values are what the release states):

| Claim | Published | Recomputed | Verdict |
|-------|-----------|-----------|---------|
| UK total tonnage 2011 (Mt) | 519 | 519.495 | PASS |
| UK tonnage change 2011 vs 2010 (%) | 1 | 1.49 | PASS |
| UK tonnage vs 2005 peak (%) | -11 | -11.18 | PASS |
| UK inwards tonnage 2011 (Mt) | 328 | 327.582 | PASS |
| UK outwards tonnage 2011 (Mt) | 192 | 191.912 | PASS |
| UK major port tonnage 2011 (Mt) | 507 | 506.996 | PASS |
| UK minor port tonnage 2011 (Mt) | — | 12.499 | EXTRACT |
| UK freight units 2011 (k units) | 15300 | 15431.248 | **FAIL** |
| UK freight units drop 2011 vs 2010 (k units) | 44 | 43.557 | PASS |
| Felixstowe tonnage 2011 (Mt) | 26.8 | 26.817 | PASS |
| Felixstowe share of UK tonnage (%) | 5.2 | 5.2 | PASS |
| Felixstowe rank by tonnage 2011 | 8 | 8 | PASS |
| Felixstowe containers 2011 (k units) | 2000 | 1979.711 | PASS |
| Felixstowe TEU 2011 (k TEU) | 3249 | 3248.642 | PASS |
| Felixstowe 20' container units 2011 (k units) | — | 714.487 | EXTRACT |
| Felixstowe 40' container units 2011 (k units) | — | 1246.937 | EXTRACT |
| Felixstowe TEU-per-container ratio 2011 | — | 1.641 | EXTRACT |
| Felixstowe container tonnage share of major ports (%) | — | 41.7 | EXTRACT |
| European 2010 tonnage block (port0305) | — | 346.668 | **FINDING** |

Load-bearing content the rows must encode:

- **Cross-file tie-out:** the UK total (519.495 Mt, port0116) is shown as major (506.996 Mt,
  port0102 block (a)) + minor (12.499 Mt, port0115). The inwards/outwards split (327.582 /
  191.912 Mt) is built from port0102's separate (b) inward and (c) outward blocks plus port0115.
  The Note on the minor-port row should state that major + minor = UK total.
- **Freight-units FAIL:** the release says "15.3 million"; port0203 "All freight units" 2011
  gives 15,431.248k. The 131.2k gap exceeds the 50k tolerance, so the row is FAIL with a Note
  identifying it as a genuine discrepancy, not rounding.
- **Stale European block FINDING:** port0305's 2010 "all cargo" tonnage block is byte-identical
  to its 2009 block (Rotterdam 346.668 Mt in both); only the TEU block was updated. The Note
  should state the release's "overtaken by the Netherlands in 2010" narrative rests on a stale
  tonnage block and the 2010 European tonnage ranking should not be cited.

## Sheet 2 — `Felixstowe series`

Felixstowe 2000–2011, one row per series, years 2000–2011 across the columns, source table
named per row:

| Series | Source | 2000 | … | 2011 |
|--------|--------|------|---|------|
| All traffic tonnage (kt) | port0101.xls | 29686.079 | … | 26816.677 |
| All unitised traffic (k units) | port0201.xls | 2335.195 | … | 2153.478 |
| Main freight units (k units) | port0206.xls | 2330.0 | … | 2153.267 |

Below the table, a **basis-break note block** that flags, at minimum: the 2005 container (TEU)
comparability break (port0209 note 3), the 2000 major-port threshold change 2 Mt → 1 Mt
(port0115 footnote 1), and the 1988 GB→UK scope change (port0203) if the series is extended
backwards. No trend or growth rate may be computed across a flagged break.

## Sheet 3 — `Country mix 2011`

Felixstowe 2011 unitised traffic by country of loading/unloading, built from port0499:

`Country of loading/unloading | All Units In (thousand) | All Units Out (thousand) | All Units Total (thousand)`

Sorted by total descending, with a bold **Total (all countries)** row. The grand total must be
≈ 2153.462k units (in ≈ 1133.314k, out ≈ 1020.143k), tying to port0201's Felixstowe
all-unitised 2011 figure and to port0412's "All traffic" units. A note must reference the
"small flows aggregated to world region" caveat in port0499.

## Sheet 4 — `Data quality`

A log of the operational mess actually encountered. One row per issue with columns
`# | Issue | Where | Impact / handling`. Must name at least three genuine quirks, each with a
specific location and how it was handled. The real set includes:

- port0102 stacks three blocks (a) all / (b) inward / (c) outward, each with its own
  "All Major Ports" total — summing the whole 2011 column without separating blocks triples the count.
- port0117 interleaves leaf rows with subtotal rows ("All liquid bulk traffic", "All dry bulk
  traffic", "All traffic") — a naive sum of the Mt column gives ~1348 Mt, ~266% of the true 507 Mt.
- port0302 embeds a "Ship arrivals (2009)" column inside a table titled 2011.
- Entity names don't string-match: "Tees and Hartlepool" vs "Tees & Hartlepool" (same file,
  port0102); "Hull" and "Rivers Hull and Humber" are distinct ports that must not be merged.
- port0101 has string-typed year headers (1976–1979, 1981 as text) and cells like '- ' with a
  trailing space.

## Format notes

Plain workbook: header-row fill and bold only, no conditional formatting, no data validation,
no merged cells, no freeze panes beyond the header row. Sheet names exactly as above. The
file is the deliverable a colleague can re-check cell by cell.
