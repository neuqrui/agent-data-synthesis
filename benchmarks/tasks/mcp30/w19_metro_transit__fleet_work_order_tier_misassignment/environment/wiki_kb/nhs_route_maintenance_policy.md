# NHS Route Segment Maintenance Policy (v2.1 - ACTIVE)
**Effective:** 2024-09-01 | **Owner:** Infrastructure Division

## 1. Scope
Covers all 680 National Highway System (NHS) route segments in the MetroLink service area.
- NHS Code 10: 350 segments (primary arterial)
- NHS Code 150: 7 segments
- NHS Code 173: 7 segments
- NHS Code 4: 7 segments
- NHS Code 70: 7 segments
- NHS Code 5: 6 segments
- Remaining codes: 306 segments

## 2. Maintenance Responsibility
- **State Highway Agency:** 400 segments (58.8%)
- **MetroLink PTA:** 180 segments (26.5%)
- **County/Municipal:** 100 segments (14.7%)

## 3. Inspection Frequency
- Primary arterial (Code 10): Quarterly (every 90 days)
- Secondary (all other codes): Semi-annual (every 180 days)
- Geometry data (MULTILINESTRING) must be updated within 30 days of any route change.

## 4. Thresholds
- Segment length < 500 ft: flagged for review (minimum viable segment).
- Maintenance backlog > 30 days: auto-escalate to Infrastructure Director.
- Backlog > 60 days: Board-level incident report required.

## 5. Exemptions
- Segments under active State Highway Agency construction are exempt from MetroLink inspection for the duration of the project (max 12 months).
- Segments with `maintenance_responsibility_id` = SHA are not subject to MetroLink KPI scoring.
