# Deliverable shape — organic_2020_retrospective.docx

A single Word document: a trade-industry news article on the long-run decline in UK organic farming since the 2008 peak, built from the final 2020 DEFRA organic statistics release (PDF) and its companion dataset (ODS).

## File

- Name: `organic_2020_retrospective.docx`
- Format: .docx, plain newsroom styling (bold headline, italic standfirst, Normal-style body; no tables, images, or special formatting required)

## Structure (in order)

1. **Headline** — one line, AP style, states the news (the 2008-peak decline in UK organic area per the final 2020 statistics).
2. **Standfirst** — one or two sentences under the headline summarizing the piece.
3. **Body** — 300–500 words (headline and standfirst excluded), AP style (US edition), neutral factual tone. Must carry, in roughly this order:
   - **Hook / long-run decline**: 2008 peak of 743.5 thousand hectares (the maximum of the 2002–2020 series in the dataset's `Land_area` sheet, edging out 2002's 741.2) → 489.0 thousand hectares in 2020 → 34% decline.
   - **Scope**: the 489.0k ha total is fully organic plus in-conversion; fully organic-only is 457.6k ha (with 31.3k ha in conversion, up 12% in 2020); the fully-organic-only decline from 619.3k ha (2008) is ~26%, not 34%.
   - **Operators**: 5,754 in 2020 (reconciling the release's "5.8 thousand" key-finding vs "just over 5.7 thousand" prose), down 6.1% year on year, with the "not directly comparable" caveat (2018 reclassification not backdated; 2020 operator grouping by some control bodies).
   - **Regional drill-down**: England 301.8 thousand hectares as the largest country; South West 146.7 thousand hectares as the largest English region (and largest operator base, 1,415).
   - **Operator-type split**: 3,407 producers only / 197 producer-processors / 2,150 processors only (Table 7).
   - **Livestock (optional but expected)**: fully-organic-only basis — cattle 303.9 thousand head (+1.0%, 3.2% of UK herd), sheep 731.2 thousand (−6.5%), pigs 27.2 thousand (−20%), poultry ~3.8 million (+11%).
4. **Sources** — a closing section with the full URLs of both files:
   - `https://assets.publishing.service.gov.uk/media/60d3486de90e07439ba751d5/Organic_Farming_2020_stats_notice-24jun21.pdf`
   - `https://assets.publishing.service.gov.uk/media/60d3487ae90e07438a92df6c/2020_Organic_farming_dataset-24jun21.ods`

## Numbers that must tie out (from the references)

| Figure | Value | Source |
|--------|-------|--------|
| 2020 total organic area | 489.0 thousand ha | PDF §1.1 / Table 1.1; ODS `Land_area` |
| 2008 peak (total) | 743.5 thousand ha | ODS `Land_area` (series max; 2002 = 741.2) |
| Decline since 2008 | 34% (34.2% computed) | PDF §1.1, verified on total scope |
| 2020 fully organic only | 457.6 thousand ha | PDF Table 1.1 / Table 3.1; ODS `Land_area` |
| 2020 in conversion | 31.3 thousand ha (+12%) | PDF Table 1.1 |
| 2008 fully organic only | 619.3 thousand ha | ODS `Land_area` |
| 2020 operators | 5,754 (−6.1%) | ODS `Operators`; PDF Tables 7/8 |
| Operator split | 3,407 / 197 / 2,150 | PDF Table 7 |
| England total area | 301.8 thousand ha | PDF Table 4; ODS `Land_area` |
| South West area / operators | 146.7 thousand ha / 1,415 | PDF Tables 4, 8 |
| Cattle / sheep / pigs (fully organic) | 303.9 / 731.2 / 27.2 thousand head | PDF Table 5.1; ODS `Livestock` |

## What a wrong deliverable looks like

- Stating "34%" without tying it to the fully-organic-plus-in-conversion scope, or recomputing the decline on the fully-organic-only series (~26%) and calling that the headline decline.
- Reporting the 489.0k ha total as if it were fully-organic-only area.
- Presenting a clean operator trend (−6.1%, or the fall from the 2008 peak of 7,896) without the "not directly comparable" caveat.
- Picking "5.8k" or "5.7k" silently instead of landing on 5,754 and noting the prose mismatch.
- Inventing a 2020 regional organic share from the `na` June-area cells.
- "Correcting" a published total to match the sum of its rounded components.
