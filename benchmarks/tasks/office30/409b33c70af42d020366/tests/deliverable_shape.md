# Deliverable shape — `CTF_LISA_reconciliation_2024-25.xlsx`

A single Excel workbook reconciling the Child Trust Fund and the Lifetime ISA
at the 2024/25 snapshot, built from the September 2025 HMRC Annual Savings
Statistics release. Three sheets, in this order.

## Sheet 1 — `Side_by_Side`

Normalised side-by-side of the two products. One row per metric. Header row
must carry, at minimum, these columns (names may vary slightly, but the
concepts must be present and machine-locatable):

| Column | Meaning |
|---|---|
| Product | `CTF` or `LISA` |
| Metric | The named line item (e.g. "Stakeholder accounts", "Withdrawal charges") |
| Value | The figure, in the units given in the Units column |
| Units | As published: CTF in `thousands` (accounts) / `£ million`; LISA in `count` / `£` |
| Period_basis | CTF: `as of 5 April 2025`; LISA: `tax year 2024 to 2025` |
| Source | The source table, e.g. `CTF Table 1a`, `LISA Table 1a` |
| Value_band_sum | For CTF account-count rows: the sum of the nine value bands. Blank/`—` elsewhere |
| Band_diff | `Value_band_sum − Value` for CTF account-count rows. Blank/`—` elsewhere |
| Tolerance_note | *(optional)* Free text on the rounding treatment for the CTF rows |

Required rows (the spine — Stakeholder / Non-Stakeholder split plus All-types):

- CTF account counts (thousands): Stakeholder = 2,298; Non-Stakeholder = 485; All-types = 3,956.
- CTF market values (£ million): Stakeholder = 4,712; Non-Stakeholder = 1,328; All-types = 8,869.
- LISA tax year 2024 to 2025: house-purchase withdrawing individuals = 87,250; house-purchase withdrawal value = £1,376,927,000; unauthorised withdrawing individuals = 129,200; unauthorised withdrawal value = £408,139,000; withdrawal charges = £102,034,000.

The three CTF account-count rows must carry the band-sum and band-diff:
Stakeholder 2,299 / +1; Non-Stakeholder 484 / −1; All-types 3,956 / 0.

## Sheet 2 — `Anomaly_Log`

A table of the places where the two files genuinely disagree or do not tie.
Each row: an ID, the product, the location, the anomaly, what was observed,
what was expected, the resolution applied, and a status. Must include, at
minimum:

- The LISA withdrawal-charge ratio for **2020 to 2021** deviating from the
  stated 25% (observed ≈20.0%, i.e. ≈£34,459,000 charges on ≈£172,283,000
  unauthorised value) — flagged, not restated.
- The CTF **Table 1e** (as of 5 April 2021) omission of the
  "Matured Previously (Continuing)" account-type row — handled, not imputed.
- The CTF **Table 1a** value-band sums not tying to the published "All"
  total on the Stakeholder and Non-Stakeholder rows — published "All"
  treated as authoritative, difference carried as a rounding tolerance.

## Sheet 3 — `Period_Note`

A short institutional note (a few paragraphs) on the period-convention
alignment. It must state that CTF is an as-of **stock** (5 April 2025) and
LISA is a tax-year **flow** (2024 to 2025 = 6 April 2024 to 5 April 2025),
that the two conventions line up at the 2024/25 boundary (the CTF as-of date
is the instant that closes the LISA tax year), and that the two measure
different quantities and must not be read as the same figure or netted.

## What the completed work is NOT

- Not a multi-year trend study — scoped to the single 2024/25 snapshot.
- Not a full five-category CTF lifecycle decomposition — held to the
  Stakeholder / Non-Stakeholder split plus All-types.
- Not a "clean" comparison that papers over the disagreements — the
  disagreements are the deliverable; they must be named and resolved with a
  stated rule.
