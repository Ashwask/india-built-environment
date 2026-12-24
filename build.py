#!/usr/bin/env python3
"""Build index.html for the India Built Environment dashboard.

Reads facts/*.json (any lens present) and data/*, merges them into one model,
pre-projects the state boundaries to SVG paths, inlines everything into
template.html and writes index.html. No network access.

Checks (build fails on any of these):
  * em-dash or en-dash anywhere in index.html (dash guard)
  * a source chip id that does not resolve to an entry in the Sources tab
  * tab count not equal to lenses present plus special views
"""
import csv
import glob
import json
import os
import re
import sys

ROOT = os.path.dirname(os.path.abspath(__file__))
FACTS = os.path.join(ROOT, "facts")
DATA = os.path.join(ROOT, "data")
OUT = os.path.join(ROOT, "index.html")
TEMPLATE = os.path.join(ROOT, "template.html")

DASHES = ("\u2014", "\u2013")

# Navigation: group key, label, lens keys in order. Special views are named
# with a leading "@". Lenses found in facts/ but not listed here go to "More".
GROUPS = [
    ("start", "Start here", ["@start", "@overview"]),
    ("people", "People and homes", ["housing", "equity", "rental", "selfbuilt", "health"]),
    ("money", "Money and actors", ["money", "finance", "market", "commitments", "@actors", "pioneers"]),
    ("gov", "Governance", ["institutions", "schemes", "codes", "land", "windows"]),
    ("materials", "Materials and work", ["carbon", "materials", "contech", "workers", "safety", "skills", "education"]),
    ("climate", "Climate", ["climate", "energy", "heat", "wash", "public", "regional"]),
    ("world", "World and futures", ["global", "futures"]),
    ("states", "States", ["@states"]),
    ("sources", "Sources", ["@sources"]),
]
SPECIAL = {
    "@start": ("start", "Start here"),
    "@overview": ("overview", "Overview"),
    "@actors": ("actors", "Actors"),
    "@states": ("states", "States"),
    "@sources": ("sources", "Sources"),
}
OUT_OF_SCOPE = {"transport", "mobility"}

# Start here: plain findings for a first-time reader. Each finding shows
# sourced stat tiles from the lens files and links to its tab.
START = [
    ("Most buildings India needs are not built yet.",
     "Choices made now on design, materials and rules will last for decades.",
     ["carbon-s5"], "carbon"),
    ("Families build most homes themselves.",
     "Few use bank loans. Small loans for building in stages are hard to get.",
     ["selfbuilt-s3"], "selfbuilt"),
    ("A pucca house is often not a decent home.",
     "Many pucca homes lack a kitchen, toilet, bathroom or drain.",
     ["housing-s7"], "housing"),
    ("New homes in big cities target richer buyers.",
     "The share of new homes that low and middle income buyers can afford has fallen.",
     ["market-s6"], "market"),
    ("Buildings are a large source of emissions.",
     "Running buildings and making cement, steel and bricks each add about half.",
     ["carbon-s2", "energy-s1"], "carbon"),
    ("Rules for better buildings are mostly not in force.",
     "No state has adopted the 2024 energy codes. The new building standards are voluntary.",
     ["codes-s5", "codes-s2"], "codes"),
    ("Money for construction workers is not reaching them.",
     "Welfare boards hold a large unspent balance from the building cess.",
     ["workers-s5"], "workers"),
    ("Private giving barely reaches housing.",
     "CSR to slum development is very small next to total CSR.",
     ["money-s8"], "money"),
]

# Overview tiles: picked for decision relevance and recency. Missing ids are
# skipped with a warning, so the build never invents a tile.
OVERVIEW_TILES = [
    "carbon-s1", "carbon-s5", "housing-s1", "housing-s7", "schemes-s2",
    "schemes-s5", "finance-s1", "money-s3", "workers-s2", "workers-s5",
    "climate-s1", "heat-s12",
]

REQUIRED_LENS_KEYS = ["lens", "title", "takeaways", "headline_stats", "charts",
                      "tables", "conflicts", "gaps", "actors_mentioned", "sources"]
CHART_TYPES = {"bar", "hbar", "line", "donut", "stacked"}

# Women marker (archived Dec 2026). Set True to tag women-related items again
# and show the header filter, badges and counts.
WOMEN_MARKER = False

warnings = []


def warn(msg):
    warnings.append(msg)


def load(path):
    with open(path, encoding="utf-8") as fh:
        return json.load(fh)


def norm_url(u):
    u = (u or "").strip()
    u = re.sub(r"^https?://(www\.)?", "", u, flags=re.I)
    return u.rstrip("/").lower()


# ---------------------------------------------------------------- sources
class SourceBook:
    """Deduplicates sources by URL across lenses and datasets."""

    def __init__(self):
        self.by_url = {}
        self.entries = []

    def add(self, group, title, publisher, date, url, verify):
        key = norm_url(url) or ("nourl:" + group + ":" + title)
        if key in self.by_url:
            e = self.by_url[key]
            if group not in e["groups"]:
                e["groups"].append(group)
            if verify and verify not in e["verify_all"]:
                e["verify_all"].append(verify)
            return e["id"]
        sid = "S%d" % (len(self.entries) + 1)
        e = {"id": sid, "groups": [group], "title": title or url or "Untitled",
             "publisher": publisher or "NF", "date": date or "NF", "url": url or "",
             "verify_all": [verify] if verify else []}
        self.entries.append(e)
        self.by_url[key] = e
        return sid

    def finish(self):
        for e in self.entries:
            v = e.pop("verify_all")
            # A source counts as checked if any lens opened it.
            if any(x in ("fetched", "official", "notes") for x in v):
                e["verify"] = "fetched"
            elif v:
                e["verify"] = "snippet"
            else:
                e["verify"] = "NF"
        return self.entries


# ---------------------------------------------------------------- facts
def validate_lens(d, path):
    ok = True
    for k in REQUIRED_LENS_KEYS:
        if k not in d:
            warn("%s: missing key '%s' (rendered as empty)" % (os.path.basename(path), k))
            d[k] = [] if k not in ("lens", "title") else os.path.splitext(os.path.basename(path))[0]
            ok = False
    return ok


def clean_chart(c, lens):
    if c.get("type") not in CHART_TYPES:
        warn("%s %s: unknown chart type %r, drawn as bar" % (lens, c.get("id"), c.get("type")))
        c["type"] = "bar"
    good = []
    for s in c.get("series") or []:
        pts = []
        for p in s.get("points") or []:
            y = p.get("y")
            if isinstance(y, str):
                try:
                    y = float(y.replace(",", ""))
                except ValueError:
                    warn("%s %s: non-numeric y %r dropped" % (lens, c.get("id"), p.get("y")))
                    continue
            if y is None:
                continue
            pts.append({"x": str(p.get("x")), "y": y})
        if pts:
            good.append({"name": str(s.get("name", "")), "points": pts})
    c["series"] = good
    return bool(good)


def build_facts(book):
    lenses = {}
    for path in sorted(glob.glob(os.path.join(FACTS, "*.json"))):
        try:
            d = load(path)
        except Exception as ex:  # noqa: BLE001
            warn("%s: unreadable JSON (%s), skipped" % (os.path.basename(path), ex))
            continue
        validate_lens(d, path)
        key = d["lens"]
        if key in OUT_OF_SCOPE:
            warn("%s: lens '%s' is out of scope, skipped" % (os.path.basename(path), key))
            continue
        # local source id to global id
        local = {}
        for s in d["sources"]:
            local[s.get("id")] = book.add(key, s.get("title"), s.get("publisher"),
                                          s.get("date"), s.get("url"), s.get("verify"))

        def remap(item, where):
            out = []
            for sid in item.get("source_ids") or []:
                if sid in local:
                    out.append(local[sid])
                else:
                    warn("%s %s: source id %s not in sources list, chip dropped" % (key, where, sid))
            item["source_ids"] = out

        for s in d["headline_stats"]:
            remap(s, s.get("id"))
        charts = []
        for c in d["charts"]:
            remap(c, c.get("id"))
            if clean_chart(c, key):
                charts.append(c)
            else:
                warn("%s %s: chart has no plottable points, skipped" % (key, c.get("id")))
        d["charts"] = charts
        for t in d["tables"]:
            remap(t, t.get("id"))
            ncol = len(t.get("columns") or [])
            for r in t.get("rows") or []:
                if len(r) != ncol:
                    warn("%s %s: row length %d != %d columns" % (key, t.get("id"), len(r), ncol))
        for cf in d["conflicts"]:
            remap(cf, cf.get("topic"))
        for f in d.get("flows") or []:
            remap(f, "flow")
        d["interest_disclosure_source_ids"] = [
            local[s] for s in d.get("interest_disclosure_source_ids") or [] if s in local]
        d.pop("sources", None)
        lenses[key] = d
    return lenses


# ---------------------------------------------------------------- datasets
def read_states():
    rows = list(csv.DictReader(open(os.path.join(DATA, "state_indicators.csv"), encoding="utf-8")))
    meta = load(os.path.join(DATA, "state_indicators_meta.json"))
    cols = [c for c in rows[0].keys() if c not in ("state", "state_code")]
    numeric, categorical = [], []
    for c in cols:
        vals = [r[c] for r in rows if r[c].strip() != ""]
        if not vals:
            warn("state_indicators.csv: column %s is blank for every state, left off the map" % c)
            continue
        try:
            [float(v.replace(",", "")) for v in vals]
            numeric.append(c)
        except ValueError:
            categorical.append(c)
    return rows, meta, numeric, categorical


def project_geo():
    from shapely.geometry import shape, mapping
    from shapely.ops import transform
    import math

    g = load(os.path.join(DATA, "india_states.geojson"))
    lat0 = 22.0
    k = math.cos(math.radians(lat0))
    geoms = []
    for f in g["features"]:
        geoms.append((f["properties"]["st_nm"], shape(f["geometry"])))
    minx = min(gm.bounds[0] for _, gm in geoms) * k
    maxx = max(gm.bounds[2] for _, gm in geoms) * k
    miny = min(gm.bounds[1] for _, gm in geoms)
    maxy = max(gm.bounds[3] for _, gm in geoms)
    W = 600.0
    s = W / (maxx - minx)
    H = (maxy - miny) * s

    def proj(x, y, z=None):
        return ((x * k - minx) * s, (maxy - y) * s)

    out = {}
    for name, gm in geoms:
        p = transform(proj, gm).simplify(0.35, preserve_topology=True)
        polys = [p] if p.geom_type == "Polygon" else list(getattr(p, "geoms", []))
        parts = []
        for poly in polys:
            if poly.is_empty:
                continue
            for ring in [poly.exterior] + list(poly.interiors):
                cs = list(ring.coords)
                if len(cs) < 4:
                    continue
                parts.append("M" + "L".join("%.1f,%.1f" % (x, y) for x, y in cs[:-1]) + "Z")
        c = gm.representative_point()
        cx, cy = proj(c.x, c.y)
        out[name] = {"d": "".join(parts), "cx": round(cx, 1), "cy": round(cy, 1)}
    return {"w": round(W), "h": round(H), "states": out}


def build_datasets(book):
    ds = {}
    # state indicators: one source entry per indicator URL
    rows, meta, numeric, categorical = read_states()
    ind = {}
    for c in numeric + categorical:
        m = meta["indicators"].get(c, {})
        sid = book.add("datasets", m.get("source", c), "State indicators", m.get("year"),
                       m.get("url"), "fetched" if "fetched" in (m.get("tag") or "") else "snippet")
        ind[c] = {"label": m.get("label", c), "unit": m.get("unit", ""), "year": m.get("year") or "NF",
                  "note": m.get("notes", ""), "src": [sid], "kind": "num" if c in numeric else "cat"}
    srows = []
    for r in rows:
        o = {"state": r["state"]}
        for c in numeric:
            v = r[c].strip()
            o[c] = float(v.replace(",", "")) if v else None
        for c in categorical:
            o[c] = r[c].strip() or None
        srows.append(o)

    # CSR by state
    csr = load(os.path.join(DATA, "csr_built_env.json"))
    cm = csr["meta"]
    csr_sid = book.add("datasets", "CSR Expenditure: District and Sector Wise (MCA CDM)",
                       "MCA via India Data Portal", "2026-11-26", cm.get("source_url"), "fetched")
    latest = cm["years"][-1]
    csr_ind = {}
    for sec in cm["core_sectors"]:
        slug = re.sub(r"[^a-z]+", "_", sec.lower()).strip("_")
        for mode in ("latest", "total"):
            key = "csr_%s_%s" % (slug, mode)
            csr_ind[key] = {
                "label": "CSR spend: %s (%s)" % (sec, "FY" + latest if mode == "latest" else "cumulative FY2014-15 to FY" + latest),
                "unit": "Rs crore", "year": latest if mode == "latest" else "2014-15 to " + latest,
                "note": " ".join(cm.get("honesty_flags", [])[:3]), "src": [csr_sid], "kind": "num"}
            for o in srows:
                st = csr["states"].get(o["state"])
                v = None
                if st and sec in st.get("sectors", {}):
                    sd = st["sectors"][sec]
                    v = sd.get("total") if mode == "total" else sd.get("by_year", {}).get(latest)
                o[key] = v
    ds["states"] = {"rows": srows, "indicators": ind, "csr_indicators": csr_ind,
                    "numeric": numeric, "categorical": categorical,
                    "about": meta.get("_about", "")}

    # actors
    a = load(os.path.join(DATA, "actors.json"))
    am = a["meta"]
    ds_actor_sid = book.add("datasets", am.get("title", "Actor directory"), "Compiled register",
                            am.get("as_of"), "", "notes")
    keep = ["id", "name", "acronym", "type_group", "type", "sub_sectors", "roles", "hq_city",
            "hq_state", "states_of_operation", "what_they_do", "scale_metric",
            "rainmatter_partner", "website", "source_url", "verification"]
    ds["actors"] = {"rows": [{k: x.get(k) for k in keep} for x in a["actors"]],
                    "src": [ds_actor_sid], "method": am.get("method", ""),
                    "rule": am.get("states_of_operation_rule", "")}

    # institutions + definitions
    inst = load(os.path.join(DATA, "institutions.json"))
    ds["institutions"] = {"nodes": inst["nodes"], "edges": inst["edges"],
                          "src": [book.add("datasets", inst["meta"]["title"], "Compiled register",
                                           inst["meta"].get("as_of"), "", "notes")]}
    df = load(os.path.join(DATA, "definitions.json"))
    ds["definitions"] = {"rows": df["definitions"],
                         "src": [book.add("datasets", df["meta"]["title"], "Compiled register",
                                          df["meta"].get("as_of"), "", "notes")]}

    # codes register
    cs = load(os.path.join(DATA, "codes_standards.json"))
    ds["codes"] = {"rows": cs["items"], "not_found": cs.get("not_found", []),
                   "src": [book.add("datasets", cs["meta"]["title"], "Compiled register",
                                    cs["meta"].get("compiled"), "", "notes")]}

    # commitments register
    cr = load(os.path.join(DATA, "commitments.json"))
    for r in cr["rows"]:
        st = (r.get("status") or "unknown").strip()
        low = st.lower()
        if low.startswith("on track"):
            r["status_group"] = "On track"
        elif low.startswith("behind"):
            r["status_group"] = "Behind"
        elif low.startswith("n/a"):
            r["status_group"] = "Not applicable"
        elif low.startswith("unknown"):
            r["status_group"] = "No published status"
        else:
            r["status_group"] = "Other"
    ds["commitments"] = {"rows": cr["rows"],
                         "src": [book.add("datasets", cr["title"], "Compiled register",
                                          cr.get("as_of"), "", "notes")]}

    # schemes register (trimmed fields)
    sc = load(os.path.join(DATA, "schemes_built_env.json"))
    sm = sc["meta"]
    sch_sid = book.add("datasets", "The Schemes Register, release schemes-register-2026.12",
                       "urbanmorph/schemes", "2026-12-04", sm.get("source_url"), "fetched")
    skeep = ["name", "level", "state", "ministry_or_department", "primary_category",
             "categories", "budget_2026_27_cr", "url"]
    ds["schemes"] = {"rows": [{k: x.get(k) for k in skeep} for x in sc["schemes"]],
                     "src": [sch_sid], "method": sm.get("method", "")}
    return ds


WOMEN_RE = re.compile(
    r"\b(women|woman|female|gender|girls?|mothers?|rani\s+mistri|mahila|sewa|widows?|single\s+women)\b", re.I)


def _txt(*parts):
    out = []
    for p in parts:
        if isinstance(p, (list, tuple)):
            out.append(_txt(*p))
        elif p is not None:
            out.append(str(p))
    return " ".join(out)


def tag_women(lenses):
    """Tag stat tiles, charts, tables (and their rows) and conflicts that mention women."""
    total, tabs = 0, 0
    for key, d in lenses.items():
        n = 0
        for s in d["headline_stats"]:
            s["women"] = bool(WOMEN_RE.search(_txt(s.get("label"), s.get("note"), s.get("value"), s.get("unit"))))
            n += s["women"]
        for c in d["charts"]:
            names = [x.get("name") for x in c["series"]] + [p.get("x") for x in c["series"] for p in x["points"]]
            c["women"] = bool(WOMEN_RE.search(_txt(c.get("title"), c.get("note"), c.get("unit"), names)))
            n += c["women"]
        for t in d["tables"]:
            rows = [i for i, r in enumerate(t.get("rows") or []) if WOMEN_RE.search(_txt(r))]
            t["women_rows"] = rows
            t["women"] = bool(rows) or bool(WOMEN_RE.search(_txt(t.get("title"), t.get("columns"))))
            n += t["women"]
        for cf in d["conflicts"]:
            cf["women"] = bool(WOMEN_RE.search(_txt(cf.get("topic"), cf.get("values"))))
            n += cf["women"]
        d["women_count"] = n
        total += n
        tabs += 1 if n else 0
    return total, tabs


def match_actors(lenses, actors):
    names = {}
    for x in actors:
        names[x["name"].lower()] = x["name"]
        ac = (x.get("acronym") or "").strip()
        if ac and ac != "NF":
            names.setdefault(ac.lower(), x["name"])
    for d in lenses.values():
        out = []
        for m in d.get("actors_mentioned") or []:
            hit = names.get(str(m).lower().strip())
            if not hit:
                base = re.sub(r"\s*\(.*?\)\s*", " ", str(m)).strip().lower()
                hit = names.get(base)
            out.append({"name": str(m), "actor": hit})
        d["actors_mentioned"] = out


# ---------------------------------------------------------------- nav
def build_nav(lenses):
    nav = []
    placed = set()
    for gkey, glabel, items in GROUPS:
        tabs = []
        for it in items:
            if it.startswith("@"):
                key, label = SPECIAL[it]
                tabs.append({"key": key, "label": label, "special": True})
            elif it in lenses:
                tabs.append({"key": it, "label": lenses[it]["title"], "special": False})
                placed.add(it)
        if tabs:
            nav.append({"key": gkey, "label": glabel, "tabs": tabs})
    extra = [k for k in sorted(lenses) if k not in placed]
    if extra:
        more = {"key": "more", "label": "More",
                "tabs": [{"key": k, "label": lenses[k]["title"], "special": False} for k in extra]}
        nav.insert(len(nav) - 2, more)
    return nav


def collect_ids(obj, acc):
    """Collect every source id referenced anywhere in the model."""
    if isinstance(obj, dict):
        for k, v in obj.items():
            if k in ("source_ids", "src", "interest_disclosure_source_ids") and isinstance(v, list):
                acc.update(v)
            else:
                collect_ids(v, acc)
    elif isinstance(obj, list):
        for v in obj:
            collect_ids(v, acc)


def main():
    book = SourceBook()
    lenses = build_facts(book)
    datasets = build_datasets(book)
    match_actors(lenses, datasets["actors"]["rows"])
    women_total, women_tabs = tag_women(lenses) if WOMEN_MARKER else (0, 0)
    sources = book.finish()
    nav = build_nav(lenses)

    tiles = []
    stat_index = {s["id"]: (k, s) for k, d in lenses.items() for s in d["headline_stats"]}
    for tid in OVERVIEW_TILES:
        if tid in stat_index:
            tiles.append({"lens": stat_index[tid][0], "id": tid})
        else:
            warn("overview tile %s not found, skipped" % tid)

    start = []
    for head, line, sids, lens in START:
        found = [{"lens": stat_index[s][0], "id": s} for s in sids if s in stat_index]
        for s in sids:
            if s not in stat_index:
                warn("start stat %s not found, skipped" % s)
        if found and lens in lenses:
            start.append({"head": head, "line": line, "stats": found, "lens": lens})

    disclosure = None
    for k, d in lenses.items():
        if d.get("interest_disclosure"):
            disclosure = "Rainmatter Foundation co-invested in CarbonStrong (materials)."
            break

    model = {
        "lenses": lenses,
        "order": [t["key"] for g in nav for t in g["tabs"] if not t["special"]],
        "nav": nav,
        "sources": sources,
        "datasets": datasets,
        "overview_tiles": tiles,
        "start": start,
        "disclosure": disclosure,
        "women": {"items": women_total, "tabs": women_tabs} if WOMEN_MARKER else None,
        "geo": project_geo(),
    }

    # chip check: every referenced id must exist in the Sources tab
    ids = set()
    collect_ids(model, ids)
    known = {s["id"] for s in sources}
    missing = sorted(ids - known)
    assert not missing, "source chips without a Sources entry: %s" % missing

    # tab check: lenses present plus special views
    tab_keys = [t["key"] for g in nav for t in g["tabs"]]
    n_special = sum(1 for g in nav for t in g["tabs"] if t["special"])
    assert len(tab_keys) == len(set(tab_keys)), "duplicate tab keys"
    assert len(tab_keys) == len(lenses) + len(SPECIAL), (
        "tabs %d != lenses %d + special %d" % (len(tab_keys), len(lenses), len(SPECIAL)))
    assert n_special == len(SPECIAL)
    assert set(model["order"]) == set(lenses), "a lens is missing from the nav"

    blob = json.dumps(model, ensure_ascii=True, separators=(",", ":"))
    blob = blob.replace("</", "<\\/")
    tpl = open(TEMPLATE, encoding="utf-8").read()
    assert "/*MODEL*/null" in tpl, "template placeholder missing"
    html = tpl.replace("/*MODEL*/null", blob, 1)

    # dash guard
    # The model is ASCII-escaped, so also catch the escaped forms (\u2014, \u2013)
    # and HTML entities that would render as a dash.
    pat = "[%s]|\\\\u201[34]|&mdash;|&ndash;|&#821[12];|&#x201[34];" % "".join(DASHES)
    bad = [(m.start(), html[max(0, m.start() - 60):m.start() + 20]) for m in re.finditer(pat, html, re.I)]
    if bad:
        for pos, ctx in bad[:20]:
            print("DASH at %d: ...%s..." % (pos, ctx.replace("\n", " ")), file=sys.stderr)
        sys.exit("dash guard failed: %d em/en dashes in index.html" % len(bad))

    with open(OUT, "w", encoding="utf-8") as fh:
        fh.write(html)

    n_stats = sum(len(d["headline_stats"]) for d in lenses.values())
    n_charts = sum(len(d["charts"]) for d in lenses.values())
    n_tables = sum(len(d["tables"]) for d in lenses.values())
    print("lenses: %d  tabs: %d (%d special)" % (len(lenses), len(tab_keys), n_special))
    print("stats: %d  charts: %d  tables: %d  sources: %d (deduped)" % (n_stats, n_charts, n_tables, len(sources)))
    n_cmp = sum(1 for d in lenses.values() for x in d["headline_stats"] + d["charts"] if x.get("computed"))
    print("computed items (stats and charts): %d" % n_cmp)
    if WOMEN_MARKER:
        print("women-tagged items: %d across %d tabs" % (women_total, women_tabs))
    else:
        print("women marker: archived (WOMEN_MARKER = False)")
    print("index.html: %.2f MB" % (os.path.getsize(OUT) / 1e6))
    if warnings:
        print("warnings (%d):" % len(warnings))
        for w in warnings:
            print("  " + w)
    print("dash guard: pass; chip check: pass; tab check: pass")


if __name__ == "__main__":
    main()
