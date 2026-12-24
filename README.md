# India Built Environment

A one-file dashboard on the state of India's built environment. It covers homes, buildings, materials, workers, money, rules and climate. It also shows the roles of the state, the market, society, CSR and philanthropy. Data runs to 24 Dec 2026.

`index.html` works offline. It makes no network requests. All data, styles and scripts are inline.

## What is on the page

Eight tabs, one row: **Start here**, **Map**, **Building**, **Climate**, **Rules**, **Money**, **Who's involved** and **Sources**. On phones the tabs sit in a bottom dock.

- **Start here**: a skyline headline (solid buildings are built, dashed ones are not built yet), three key numbers, eight findings, and "The big picture" (the next decades, and how India compares).
- **Map**: a state map. Pick an indicator by theme; the readout shows the selected state's value and rank. The ranking and full table sit under "See all states".
- **Building**, **Climate**, **Rules**, **Money**: each topic file in `facts/` is one question section. A section shows a plain question, a short plain answer, up to three key numbers and one chart. Everything else (other figures, charts, tables, registers, "Figures disagree" and "Not found") is under "See all figures for this question". Building has three chapters: Homes, Making buildings and People who build.
- **Who's involved**: organisation cards from `data/actors.json`, grouped by government, companies, civil society and funders, with filters and a table view. Pioneers follow.
- **Sources**: "Words used" (a glossary of short forms that stay on the page) and every source, listed once.
- **Old links**: `#housing`, `#overview`, `#states`, `#actors` and other old hashes open the right tab and scroll to the section. Section links use `#q-<topic>`.
- **Women marker (archived)**: the tagging code stays in `build.py` (`tag_women`) behind `WOMEN_MARKER = False`. The current template has no women filter UI.
- **Charts and computed figures**: as before. Computed figures carry `"computed": true`, a `derived_from` list and a note naming both inputs.

Navigation, questions, plain answers and key charts live in `build.py` (`TABS`, `QUESTIONS`, `ANSWERS`, `KEY_CHARTS`, `GLOSSARY`, `DISPLAY`).

## Plain language

`tools/plain_language.py` rewrites only the human-readable fields in `facts/*.json` (titles, takeaways, labels, notes, chart and table titles, column headers, conflict topics, gaps). It never touches values, units in the facts files, dates, sources or table cells. Its replacement map is explicit and the script is safe to run again (a second run changes nothing). Chart category names, units and state indicator labels get short plain names at build time (`SHORT` in `build.py`); the data files keep their original wording. Transport and metro lines are dropped from charts and money flows at build time (out of scope).

## How to rebuild

```
python3 build.py
```

Needs Python 3 and `shapely` (for the state map). The build reads every `facts/*.json`, so a new lens file appears as a new tab. Add its key to a chapter in `TABS` and give it a question in `QUESTIONS`. Otherwise it goes under an extra "More" tab.

The build fails if:

- `index.html` contains an em-dash or en-dash, in any form;
- a source chip points to no entry in the Sources tab;
- the tab count is not the eight tabs in `TABS`, or a topic file is not in exactly one tab.

## Data honesty rules

- Show only sourced figures. Do not add general-knowledge numbers.
- Show gaps as **NF** (not found). A blank is not a zero.
- Mark figures from search summaries as **unverified**.
- When sources disagree, list each value. Do not average or merge them.
- Use "to" for ranges. Never use em-dashes or en-dashes.
- Transport and mobility are out of scope.
- No calls to action. This page is for transparency only.

Interest disclosure: Rainmatter Foundation co-invested in CarbonStrong (materials).
