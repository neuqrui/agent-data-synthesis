Subject: CTF vs LISA, 2024/25 snapshot — side-by-side for the Alderbrook note

Hi Tom,

Alderbrook's research team came back to us on the lifecycle-products question we teed up last month. They want the Child Trust Fund and the Lifetime ISA put side by side at the 2024/25 snapshot, in a form their analysts can open and trust without a follow-up call. It's a one-off ask, not the routine September release review, so I'd like it in your folder by Friday rather than folded into the annual cycle. You're the right person for it — you built the 2024 reconciliation and you know where the seams in these HMRC files are.

Everything you need is in the two source files I've dropped in with this note: `01-Child_Trust_Fund_Tables_2025.ods` and `03-Lifetime_ISA_Tables_2025.ods`, both from the September 2025 HMRC Annual Savings Statistics release. The CTF side is the stock — market values as of 5 April 2025, Table 1a on the `CTF_Market_Values` sheet. Hold the comparison to the Stakeholder / Non-Stakeholder split plus the All-types total; the matured categories are carried inside the All-types figure, so you don't need to decompose the full five-category lifecycle, but don't drop them either. The LISA side is the flow — the 2024 to 2025 row of Table 1a (Yearly LISA withdrawals) on the `Lifetime_ISA_sheet`: the house-purchase withdrawal count and value, and the unauthorised-withdrawal count, value, and the withdrawal charges.

Build it as a single workbook, `CTF_LISA_reconciliation_2024-25.xlsx`, with three sheets:

1. `Side_by_Side` — one row per metric, normalised across the two products. For each row carry the product, the metric, the value with its units, the period basis, and the source table. The line items, labelled exactly as follows, are: for the CTF, **Stakeholder accounts**, **Non-Stakeholder accounts**, **All-types accounts** (in thousands of accounts) and **Stakeholder market value**, **Non-Stakeholder market value**, **All-types market value** (in £ million); for the LISA, **House-purchase withdrawing individuals**, **House-purchase withdrawal value**, **Unauthorised withdrawing individuals**, **Unauthorised withdrawal value**, and **Withdrawal charges** (in headcounts and whole £). For the three CTF account-count rows, also carry the value-band sum and the difference (band sum minus the published "All" total) — that's the tolerance column. I want to see the rounding, not have it hidden.
2. `Anomaly_Log` — the places where the two files genuinely disagree or don't tie, each with the location, what you observed, what you'd expect, and the resolution you applied.
3. `Period_Note` — a short institutional note on the period-convention alignment.

The judgment is the whole point of this, so let me be explicit about the calls I expect you to make, because a clean, contradiction-free comparison would be the wrong answer here:

- The two products use different period conventions. CTF is an as-of date; LISA is reported by tax year. Don't assume the two are the same kind of period — work out how they line up at the 2024/25 boundary and say so in the note, and be clear about what each one actually measures so nobody downstream reads the two as the same quantity.
- The CTF value-band sums do not tie to the published "All" total on every row. Treat the published "All" as authoritative and carry the difference as a tolerance. Do not edit a band to force the tie.
- The LISA withdrawal-charge ratio is not uniform across the seven years. The stated rule is a 25% unauthorised-withdrawal charge, and most years reconcile to about 25% — but one year does not. Flag that year in the anomaly log with the year named and the observed ratio, and do not restate the published figure to force 25%. The release notes in the LISA file will tell you why it differs.
- The 2021 CTF snapshot (Table 1e) is missing one of the five account-type rows. Handle the absent category — exclude it from any roll-up — rather than impute a value for it.

Units matter and the files round differently, so keep the CTF figures in thousands of accounts and £ million as published, and the LISA figures in headcounts and whole £ as published. Don't rescale. These HMRC files also carry their usual marker and rounding conventions — read a `[revised]` flag or a suppressed cell for what it is, and don't treat a rounded figure as exact.

When it's done, send the workbook back and I'll take it to Alderbrook.

— Priya
Head of Savings Products, Kestrel Savings Research
