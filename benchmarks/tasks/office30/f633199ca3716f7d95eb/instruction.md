Subject: Felixstowe container data pack — verified figures for Thursday

Hi James,

This has jumped ahead of the Southampton work. A London infrastructure fund is in on Thursday (27th) to talk about a terminal investment at Felixstowe, and they've asked to see the container and ro-ro picture for the port with the numbers we'd actually put in front of them. I'm not sending a figure I haven't personally tied to the source table, so I need a clean, auditable pack on Felixstowe before the meeting — in my inbox by end of day Wednesday.

The source is the DfT's *UK Port Freight Statistics: 2011 final figures* — the September 2012 release (the PDF) plus its XLS data package (port0101 through port0603, the long-format port0498/port0499, and the maritime-table-index crosswalk) — all in the shared folder. Work from the tables, not the release's prose. The release is where you take the claims from; the tables are where you prove them.

What I need is a single workbook, **Felixstowe_container_audit_2011.xlsx**, with four sheets:

**1. Tie-out** — one row per figure I'm going to quote. Columns: `Ref`, `Claim checked`, `Release ref` (page), `Source table(s)`, `Source cell / row`, `Units`, `Published value`, `Recomputed value`, `Delta`, `Tolerance`, `Verdict`, `Note`. Make the Delta a live formula (recomputed minus published), not a typed number — I want to be able to re-run the arithmetic. Verdicts are PASS / FAIL / FINDING / EXTRACT.

Carry in the release's UK headline — total tonnage, the inwards/outwards split, and the freight-units figure. The UK total isn't in one table: it's the major-port total (port0102) plus the minor-port total (port0115), so show that decomposition rather than a single number. Then the Felixstowe-specific claims from the top-ports and container pages: Felixstowe tonnage, its rank and share of UK tonnage, containers, TEU, the 20'/40' split from port0412, the TEU-per-container ratio, and its container-tonnage share of the major ports. Also check the European comparison table (port0305) for the 2010 figures the release's "overtaken by the Netherlands" line rests on — I want to know whether that block is actually 2010 data before we quote it.

Pass/fail is judged against the release's own rounding, not exact equality. A tonnage figure stated to the whole Mt passes within 0.5 Mt; a figure stated to one decimal Mt within 0.05 Mt; a unit figure stated to the nearest million within 50k; a unit figure stated to the nearest thousand within 0.5k; a percentage within half a point. Where the gap is bigger than the release's rounding step it's a real discrepancy — log it as FAIL and say so in the Note, don't wave it through as rounding. If a figure is something I've asked for but the release never states (the size split, the ratio, the tonnage share), mark it EXTRACT and just carry the table value.

**2. Felixstowe series** — Felixstowe 2000–2011: tonnage (port0101), all unitised traffic (port0201), main freight units (port0206), one row per series with the years across the columns and the source table named per row. Flag the basis breaks in a note block under the table — the 2005 container comparability break, the 2000 major-port threshold change (2 Mt → 1 Mt), and the GB→UK scope change at 1988 if you extend backwards. Don't span a break silently.

**3. Country mix 2011** — build Felixstowe's 2011 unitised traffic by country of loading/unloading from port0499 (the long-format file): country, units in, units out, units total, sorted by total, with a grand-total row. Watch the "small flows aggregated to world region" note before you trust any subtotal.

**4. Data quality** — a log of the mess you actually hit. One row per issue: what, where, and how you handled it. At minimum the stacked-block structure in port0102 (all / inward / outward each carry their own total), the subtotal rows in port0117, the 2009 ship-arrivals column sitting in a 2011 table (port0302), the entity-name mismatches (Tees and Hartlepool vs Tees & Hartlepool; Hull vs Rivers Hull and Humber), and the string-typed year headers and the '- ' cells in port0101.

The whole point is that a colleague with the same folder can re-check every row against the table it cites. If a number in the workbook doesn't trace back to a named cell, it doesn't go in. No charts, no maps — port0306/0307 are PDF maps and are out of scope.

Send it back when it's done and I'll run it against the tables before it goes to the client.

Ruth Calder
Director, Hawes & Calder Maritime Consulting
