# Deliverable shape

Two files, both saved in the same folder as the source factsheet:

## 1. `jordan_exposure_memo.docx`

A boardroom-concise Word memo (~2 pages) addressed to the Investment
Committee, dated 11 November 2026, from the Senior Analyst, Sovereign &
Trade Credit.

Required sections, in this order:

1. **Recommendation** — stakes the position in the first section: cap the
   Jordan-domiciled exposure at £15.0m, a £3.4m reduction on the current
   £18.4m market value, executed in two equal tranches of £1.7m (tranche 1
   this month, tranche 2 by end of Q1 2027). States plainly that this is a
   de-risk, not a market exit.
2. **What the data say** — the diagnosis, led by the summary-page figures:
   the headline trade decline, the fall in UK exports against the rise in
   UK imports, the compression of the total surplus, and the collapse of
   the services surplus even as total services trade grew. Includes the
   2016–2025 calendar-year trend and the UK market-share trend versus the
   4.5% benchmark, and the end-2024 FDI stocks.
3. **Basis and comparability** — for each claim, which statistical basis is
   authoritative (ONS seasonally adjusted for the headline and every £
   figure; ONS non-SA for commodity colour; HMRC for regional flows;
   UNCTAD for the Jordan-side $ context) and the statement that no £ and $
   figure are mixed in a single ratio. Carries the "not available" gaps and
   the 2020 FDI sampling break as a methodological break, not a
   discontinuity.
4. **Jordan macro context** — IMF WEO figures cited as risk context, not a
   projection model (current account, government gross debt, unemployment),
   plus the UNCTAD 2025 Jordan-reported trade position.
5. **Execution and next steps** — the two tranches with timing, a monitor
   (the services-import trend), and hold criteria.

Every figure in the memo carries its source basis.

## 2. `jordan_exposure_exhibit.xlsx`

A traceable workbook the board can verify against the factsheet. Six tabs,
each with a stated source basis (repeated in the Sources tab):

- **Annual series** — 10 rows (2016–2025). Columns: `Year`,
  `Total trade (£m)`, `Exports (£m)`, `Imports (£m)`, `Trade balance (£m)`.
- **Market share** — 10 rows (2016–2025). Columns: `Year`,
  `Total share (%)`, `Goods share (%)`, `Services share (%)`.
- **FDI** — 2 rows (Outward, Inward). Columns: `Direction`,
  `Stock at end-2024 (£bn)`, `Change vs end-2023`, `Notes`.
- **Jordan context** — 8 rows (2018–2025). Columns: `Year`,
  `Exports ($bn)`, `Imports ($bn)`, `Trade balance ($bn)`.
- **Exposure** — `Item` / `Value` rows: current exposure (18.4), target
  cap (15.0), required reduction (3.4, computed as 18.4 − 15.0), tranche
  size (1.7, computed as 3.4 ÷ 2), GBP/USD rate (1.3), the 2025 UNCTAD
  trade balance in $bn (−7.8) and its £ conversion at 1.30 (−6.0,
  computed as −7.8 ÷ 1.30).
- **Sources** — one row per tab above. Columns: `Exhibit block`,
  `Source basis`, `Notes`.

## Cross-artifact consistency

Numbers in the memo must reconcile with the corresponding cells in the
exhibit (the same factsheet figures, the same committee parameters). The
2025 UNCTAD trade balance appears as −7.8 in $bn in both the Jordan
context tab and the Exposure tab, and its £ conversion is −6.0 (−7.8 ÷
1.30). Entity names (Jordan, ONS, UNCTAD, HMRC, IMF) and the factsheet
filename are spelled consistently across both files.
