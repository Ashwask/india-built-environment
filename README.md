# India Built Environment

A one-file dashboard on the state of India's built environment. It covers homes, offices and other buildings, materials, workers, climate, rules and money. It also shows the roles of the state, the market, society, CSR and philanthropy. Data runs to 24 Dec 2026.

`index.html` works offline. It makes no network requests. All data, styles and scripts are inline.

## What is on the page

Nine tabs in one row. On narrow screens (below 1024px) the tabs move to a bottom dock.

- **Start here**: the interactive skyline, three key number tiles, eight findings and "The big picture" (the next decades, and how India compares).
- **Map**: a state map. Pick an indicator by theme. The readout shows the selected state's value and rank. The ranking and full table sit under "See all states".
- **Building**: three chapters. Residential (housing, self-built homes, renting, equity, health, water and sanitation). Commercial and public (offices, other commercial buildings, commercial energy, public buildings). People who build (workers, safety, skills, architecture education).
- **Materials**: materials, who pays for better materials, and new building methods.
- **Climate**: emissions, energy, heat, climate damage and regional reconstruction.
- **Rules**: institutions, states and cities (how they run things and how money reaches them), schemes, codes, land and upcoming decisions.
- **Money**: public budgets, home loans, the property market and the commitments register.
- **Who's involved**: a role map (which kinds of organisations regulate, build, finance, research or advocate), compartments by group, compact organisation rows from `data/actors.json`, then the pioneers.
- **Sources**: "Words used" (a glossary of short forms) and every source, listed once.

Each topic file in `facts/` is one question section: a plain question, a short plain answer, up to three key numbers and one or two charts. Everything else (other figures, tables, "Figures disagree" and "Not found") is under "See all figures for this question". Section links use `#q-<topic>`. Old hashes such as `#housing`, `#overview`, `#states` and `#actors` still open the right place.

### The interactive skyline

The Start here headline is drawn as one skyline. Solid buildings are built, dashed outlines are not built yet. Point at or tap a building, a window or the sky to see a fact on materials, energy and cooling, or heat and emissions. Every number is read from the facts at render time and links to its source.

## Data honesty rules

- Show only sourced figures. Do not add general-knowledge numbers.
- **NF** means not found. A blank is not a zero.
- **Unverified** marks figures from search summaries where the source page was not opened.
- **Computed** marks figures we calculated. They carry `"computed": true`, a `derived_from` list and a note naming both inputs.
- **Figures disagree** lists each value when sources differ. Do not average or merge them. The headline uses the newest figure read from the official source.
- Use "to" for ranges. Never use em-dashes or en-dashes.
- Transport and mobility are out of scope. Metro and transport rows are dropped from charts, money flows and registers at build time.
- No calls to action. This page is for transparency only.

## Women marker (archived)

The tagging code stays in `build.py` (`tag_women`). It is off: `WOMEN_MARKER = False`. To turn it on again, set `WOMEN_MARKER = True` and rebuild. The template would then need its filter, badges and counts added back.

## Plain language

`tools/plain_language.py` rewrites only the human-readable fields in `facts/*.json` (titles, takeaways, labels, notes, chart and table titles, column headers, conflict topics, gaps). It never touches values, dates, sources or table cells. Its replacement map is explicit, and a second run changes nothing. Chart category names and units get short plain names at build time (`SHORT` in `build.py`).

Navigation, questions, plain answers, Start findings, key charts, display overrides and the glossary live in `build.py` (`TABS`, `QUESTIONS`, `ANSWERS`, `START`, `KEY_CHARTS`, `DISPLAY`, `GLOSSARY`).

## How to rebuild

```
python3 -I build.py
```

Needs Python 3 and `shapely` (for the state map). The build reads every `facts/*.json`. Add a new topic key to a chapter in `TABS` and give it a question in `QUESTIONS`, or it goes under an extra "More" tab. If `data/institutions_state_additions.json` exists, its nodes and edges are added to the institutions network (duplicate ids are skipped).

The build fails if:

- `index.html` contains an em-dash or en-dash;
- a source chip points to no entry in the Sources tab;
- a tab is missing, or a topic file is not in exactly one tab.

## Workflow

Changes go through a branch and a pull request. Do not push to `main`.

## Review

The dashboard had an adversarial review in Dec 2026 (Start here, Map and Building; Materials, Climate and the hero; Rules, Money, Who's involved and Sources). The findings and a fix log (status of each finding and what changed) are kept in the research notes, outside this repo.

Interest disclosure: Rainmatter Foundation co-invested in CarbonStrong (materials).
