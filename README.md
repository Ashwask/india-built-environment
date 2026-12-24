# India Built Environment

A one-file dashboard on the state of India's built environment. It covers homes, buildings, materials, workers, money, rules and climate. It also shows the roles of the state, the market, society, CSR and philanthropy. Data runs to 24 Dec 2026.

`index.html` works offline. It makes no network requests. All data, styles and scripts are inline.

## What is on the page

- **Overview**: 12 headline figures and an index of all lenses.
- **Lens tabs**: one tab per file in `facts/`, grouped into People and homes, Money and actors, Governance, Materials and work, Climate, and World and futures. Each tab shows takeaways, figures, charts, tables, "Figures disagree" and "Not found".
- **Extra views inside lenses**: a money flow diagram (Money), the commitments register (Commitments), the institution network and the definitions table (Who holds what), the schemes register (Schemes), and the codes register (Codes).
- **Actors**: a searchable directory of `data/actors.json`, with Rainmatter partner flags.
- **States**: a state map and a sortable table from `data/state_indicators.csv` and `data/csr_built_env.json`.
- **Sources**: every source, listed once, grouped by lens.
- **Women marker (archived)**: the women filter, badges and counts are switched off. The tagging code stays in `build.py` (`tag_women`) behind `WOMEN_MARKER = False`. To bring it back, set `WOMEN_MARKER = True` and rebuild; the template then shows the header button, the badges, the nav counts and the How to read entry again.
- **Charts and computed figures**: numeric fact tables also appear as charts (the chart comes first; the table stays). Some percentages are computed from two sourced figures in the same lens file with the same date and unit. They carry `"computed": true`, a `derived_from` list and a note naming both inputs, and show a "computed" badge. Stat tiles that are a share of a whole (unit `%` or `% of`) show a thin progress bar. The register views (Commitments, Codes, Who holds what, Schemes, Actors) add summary charts built from `data/`.

## How to rebuild

```
python3 build.py
```

Needs Python 3 and `shapely` (for the state map). The build reads every `facts/*.json`, so a new lens file appears as a new tab. Add its key to `GROUPS` in `build.py` to place it in a group. Otherwise it goes under "More".

The build fails if:

- `index.html` contains an em-dash or en-dash, in any form;
- a source chip points to no entry in the Sources tab;
- the tab count is not the lens count plus the four special views.

## Data honesty rules

- Show only sourced figures. Do not add general-knowledge numbers.
- Show gaps as **NF** (not found). A blank is not a zero.
- Mark figures from search summaries as **unverified**.
- When sources disagree, list each value. Do not average or merge them.
- Use "to" for ranges. Never use em-dashes or en-dashes.
- Transport and mobility are out of scope.
- No calls to action. This page is for transparency only.

Interest disclosure: Rainmatter Foundation co-invested in CarbonStrong (materials).
