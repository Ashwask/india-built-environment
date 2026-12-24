import json, re, sys
M = json.load(open(sys.argv[1])); out = sys.argv[2]; rfpm_js = sys.argv[3]
P = {p['name']: p for p in M['partners']}
CUR = [
 ("Ethos Foundation", "core", ["buildings", "design education", "construction workers"], "Arcause trains architecture, civil engineering and design students (400+ colleges) to treat buildings as tools for climate adaptation, comfort and equity; RFPartnerMap files it under the Buildings lens."),
 ("Indian Institute for Human Settlements (IIHS)", "core", ["cities", "habitat", "urban planning"], "National institution on the transformation of India's cities, towns and villages (research, practice, capacity). RFPartnerMap files it under the Buildings lens."),
 ("Saath Charitable Trust", "core", ["informal settlements", "urban heat", "cool roofs", "habitat"], "Climate adaptation for informal settlements through multipurpose cooperatives; Grove posts describe heat resilience and cool-roof work via Urban Resource Centres (Ahmedabad, Agra, Giridih)."),
 ("CSTEP", "core", ["low-carbon buildings", "affordable housing", "urban heat", "urban planning"], "Grove posts describe low-carbon buildings and affordable housing work, Bengaluru ward climate action plans and climate risk-informed urban planning (Dibrugarh, Silchar)."),
 ("WRI India", "core", ["cities", "urban heat", "city-regions", "informal settlements"], "Works with city and state governments on urban transitions; Grove posts cover the Bengaluru Heat Collective, Mumbai climate action, peri-urban frameworks and the Jalandhar eco city-region fellowship."),
 ("Janaagraha", "adjacent", ["cities", "municipal finance", "city climate action plans"], "City-systems and municipal finance reform; climate-friendly city action plans in 10 cities of Assam with Rainmatter support."),
 ("Praja", "adjacent", ["cities", "municipal governance"], "Urban governance and the Prajatantra Program for Urban Leadership (municipal finance, climate-responsive development)."),
 ("B.PAC (Bangalore Political Action Committee)", "adjacent", ["cities", "construction and demolition waste", "neighbourhoods"], "Neighbourhoods of the Future approach in Bengaluru; Grove posts describe a Construction and Demolition Waste Management Framework."),
 ("India Civic Summit (Oorvani Foundation)", "adjacent", ["cities", "urban heat"], "Civic information and networks for better cities; Grove post notes planned heat work in Mumbai."),
 ("Socratus", "adjacent", ["neighbourhoods", "physical infrastructure"], "Neighbourhood Initiative combining physical and digital infrastructure and experience centres for place-based change."),
 ("ReapBenefit", "adjacent", ["cities", "civic problem solving"], "Solve Ninja programme for local civic and environmental problem solving by young people."),
 ("IndusTree", "adjacent", ["materials", "bamboo"], "Bamboo and natural-fibre value chains with state livelihood missions (Odisha, Jharkhand, Nagaland, Telangana, Andhra Pradesh, NE); a building-materials supply signal, not construction work."),
 ("Punarchith", "adjacent", ["materials", "bamboo construction"], "Living lab in Chamarajanagar whose experiments include bamboo construction."),
 ("Biome Environmental Trust", "adjacent", ["ecological architecture", "rainwater harvesting", "cities"], "Groundwater and recharge outreach for Bangalore; RFPartnerMap describes it as ecological architecture, rainwater harvesting and responsible land use."),
 ("Solid Waste Management Round Table (SWMRT)", "adjacent", ["cities", "municipal waste"], "Sustainable waste management with citizens and municipalities; builds similar organisations in other towns and cities."),
 ("Asar", "adjacent", ["urban heat communication"], "Grove posts describe regional heatwave workshops for journalists and theatre on heat across many states."),
 ("Goonj", "adjacent", ["materials reuse", "disaster rehab", "local infrastructure"], "Uses cities' discards for rural development, disaster relief and rehab, and local infrastructure."),
 ("Council on Energy, Environment and Water (CEEW)", "adjacent", ["energy", "cooling", "resources"], "Policy research on energy transition, water, air, industry and land. Built-environment link (cooling, buildings energy) is from its public research areas, not stated in the Rainmatter description; verify before use."),
]
KW = re.compile(r"housing|\bhomes?\b|building|construct|cement|brick|bamboo|heat|cool roof|cooling|slum|informal settle|mason|architect|retrofit|roof|demolition|shelter|built environment|thermal|urban|cit(y|ies)|ward|municipal", re.I)
items = {}
for st, v in M['work'].items():
    for it in v.get('items', []):
        t = ' '.join([it.get('strand', ''), it.get('what', ''), it.get('theme', '')])
        if KW.search(t):
            items.setdefault(it['partner'], []).append({"state": st, "strand": it.get('strand'), "what": it.get('what'), "date": it.get('date'), "source_post": it.get('url'), "quote": it.get('quote')})
rows = []
for name, tier, tags, why in CUR:
    p = P[name]
    rows.append({
        "name": name, "website": p['url'], "relevance": tier, "built_env_touch": tags, "why_included": why,
        "rainmatter_description": p['desc'], "partner_since": p.get('year'), "focus_area": p.get('focus'), "natural_assets": p.get('assets'),
        "states_named_by_rainmatter": p.get('sRF') or [], "states_declared_by_partner": p.get('sDecl') or [], "states_from_partner_website": p.get('sWeb') or [],
        "states_named_in_grove_posts_indicative": p.get('sGrove') or [],
        "office": p.get('office'),
        "grove_work_items_built_env": items.get(name, []),
        "sources": ["https://rainmatter.org/partners", "https://github.com/Ashwask/grove-landscape (index.html model, partners.json, data/work.json)"],
    })
# RFPartnerMap ecosystem (non-Rainmatter) entries relevant to built environment
s = open(rfpm_js).read(); arr, _ = json.JSONDecoder().raw_decode(s[s.index('['):])
eco = []
for e in arr:
    if not e['rm'] and e['name'] in ("Jana Urban Space", "Habitat for Humanity India", "IIHS", "WRI India", "CEEW"):
        eco.append({"name": e['name'], "rfpartnermap_category": e['cat'], "rfpartnermap_desc": e['desc'], "states": e['states'], "rm_flag": False,
                    "note": "Listed in RFPartnerMap partners.js with rm:false (ecosystem partner, not on rainmatter.org/partners per that file)." + (" RFPartnerMap desc for this entry looks mismatched (describes green spaces and wildlife); its artefacts.js describes affordable housing and disaster shelter. Verify on habitatindia.org." if e['name'] == "Habitat for Humanity India" else "") + (" Grove (rebuilt daily from rainmatter.org/partners) does list it as a Rainmatter partner, so the rm flag in RFPartnerMap is stale." if e['name'] in P or e['name'] in ("IIHS", "WRI India", "CEEW") else "")})
meta = {
  "title": "Rainmatter Foundation partners whose work touches the built environment",
  "as_of": "grove-landscape partners.json refreshed 2026-12-24T06:36:49Z",
  "sources": {"grove_landscape": "Ashwask/grove-landscape index.html embedded model (rebuilt daily from rainmatter.org/partners and grove.rainmatter.org public posts); data/work.json read 2026-11-25 onwards", "rfpartnermap": "Ashwask/RFPartnerMap partners.js and artefacts.js (CC BY-NC 4.0, Rainmatter Foundation)"},
  "method": "Hand selection from the 86 partners on rainmatter.org/partners as mirrored by grove-landscape: keyword screen of the Foundation's description and of Grove work items (housing, building, construction, materials, bamboo, heat, cool roof, informal settlements, cities, municipal), then read and tiered by hand. core = built environment is central to the described work; adjacent = cities, materials supply, heat communication or governance that a built-environment dashboard would reference.",
  "honesty_flags": [
    "States: only states_named_by_rainmatter and states_declared_by_partner are counted as places of work in grove-landscape's own rule; states_from_partner_website is the partner's own claim; states_named_in_grove_posts_indicative is indicative only.",
    "Grove work items are an AI reading of partner posts, reviewed by hand in the grove repo; each carries the source post and a verbatim quote.",
    "No funding amounts: none are published on the pages read.",
    "No Rainmatter partner on the public list describes itself as a housing finance, building materials manufacturing or construction-worker welfare organisation; that is a gap, not an omission in extraction.",
  ],
  "counts": {"core": sum(r['relevance'] == 'core' for r in rows), "adjacent": sum(r['relevance'] == 'adjacent' for r in rows), "ecosystem_entries_rfpartnermap": len(eco)},
}
def _nd(o):
    if isinstance(o, str): return o.replace("\u2014", " - ").replace("\u2013", " - ").replace("  ", " ")
    if isinstance(o, list): return [_nd(x) for x in o]
    if isinstance(o, dict): return {k: _nd(v) for k, v in o.items()}
    return o
meta["text_note"] = "Em-dashes and en-dashes in source text are replaced with a spaced hyphen."
rows = _nd(rows); eco = _nd(eco); json.dump({"meta": meta, "partners": rows, "rfpartnermap_ecosystem_entries": eco}, open(out, 'w'), ensure_ascii=False, indent=1)
print(json.dumps(meta['counts']), meta['as_of'])
