import csv, json, re, sys, collections
src, outdir = sys.argv[1], sys.argv[2]
rows = list(csv.DictReader(open(src, encoding='utf-8')))
CATS = [
 ("Slum and urban poor", r"\bslums?\b|\bjhuggi|\bjhopad|\bbasti\b|\bmalin basti|urban poor|shahri garib|rajiv awas|in.situ slum|street vendor|night shelter|homeless"),
 ("Construction workers", r"construction workers?|building and other construction|\bbocw|construction labou?r|construction site|building workers?|nirman (shramik|kamgar|majdoor|mazdoor)|bandhkam|shramik basera"),
 ("Energy efficiency and cooling", r"energy efficien|energy conserv|\becbc\b|eco.niwas|green building|cool roof|heat action|\bcooling\b|super.efficient|air conditioners|\bujala\b|solar rooftop|rooftop solar|surya ghar|solar water heater|saubhagya|sahaj bijli|gruha jyothi|griha jyoti"),
 ("Sanitation and water in buildings", r"\btoilets?\b|\blatrines?\b|swachh?a? bharat|swachh maharashtra|\bsbm\b|septic|sewer|sewerage|har ghar jal|jal jeevan"),
 ("Housing", r"\bhousing\b|\bhouses?\b|\bawas\b|\baawas|\bawaas\b|dwelling|\bpmay|ashraya|\bashray\b|\basra\b|griha (nirman|pravesh)|\bgruha|\bgharkul|\bghar\b|\bindlu|\billu\b|\bpucca|kutcha|home loan|tenement|rent assistance|rental housing|house sites?|vas sthal|bhu.adhikaar|\bhut\b|township|residential construction|map approval|credit linked subsidy|pm janman|life mission"),
 ("Urban development", r"smart cit|\bamrut\b|urban (development|renewal|rejuvenation|transformation|infrastructure|planning|digital|challenge)|city investment|town planning|master plan|metro projects|pm.ebus|building bye|map simplification"),
 ("Building materials and construction", r"\bcement\b|\bbricks?\b|\bkiln|real estate|\brera\b|\bmasons?\b|construction and infrastructure equipment|construction works|\bbamboo|fly ?ash|construction and demolition|c ?& ?d waste|recycled aggregate|compressed earth|national test house|construction of (houses|buildings|community halls|anganwadi)|building grants|construction of buildings|\bbuilding\b(?!.*capacity)"),
]
COMP = [(c, re.compile(p, re.I)) for c, p in CATS]
EXCL = re.compile(r"warehouse|greenhouse|poly ?house|net ?house|cow ?shed|\bhostels?\b|in.house|light ?house|pack ?house|godown|capacity building|ship building|bio.toilets?|vessel|irrigation|forensic|medal|padak|puraskar|award|petroleum reserve|supreme court|secretariat|\bhouse ?hold|gaushala|nandishala|govansh|homes? for|care homes?|welfare homes|after care|home ?stay|for the aged|paalna|cr.che|national test house|child care|gr[iu]ha lakshmi|except construction", re.I)
def level_of(r):
    lv = r['level'].strip().lower(); src = r['sources']
    if lv.startswith('central'): return "Central"
    if lv.startswith('state'): return "State/UT"
    if any(k in src for k in ("budget", "outcome", "dbt")): return "Central"
    return "Unspecified (CAG audit report)"
out = []
for r in rows:
    name = r['name'].strip()
    text = f"{name} || {r['ministry_or_department']}"
    cats = []
    for c, rx in COMP:
        if rx.search(name):
            cats.append(c)
    if not cats and re.search(r"construction workers? welfare|bocw", r['ministry_or_department'] or '', re.I):
        cats.append("Construction workers")
    if not cats:
        continue
    protected = any(c in cats for c in ("Construction workers", "Slum and urban poor")) and not re.search(r"except construction|homes? for|care home", name, re.I)
    if EXCL.search(name) and not protected:
        continue
    b = r['budget_2026_27_cr'].strip()
    out.append({
        "name": name, "id": r['slug'], "level": level_of(r),
        "level_raw": r['level'].strip(), "state": r['state'].strip(), "ministry_or_department": r['ministry_or_department'].strip(),
        "register_sector": r['sector'].strip(), "categories": cats, "primary_category": cats[0],
        "audience": r['audience'].strip(), "beneficiaries": r['beneficiaries'].strip(),
        "budget_2026_27_cr": float(b) if b else None, "sources": r['sources'].strip(), "on_myscheme": r['on_myscheme'].strip(),
        "documentation_checks": f"{r['documentation_checks_passed']}/{r['documentation_checks_total']}", "url": r['url'].strip(),
    })
cnt = collections.Counter(o['primary_category'] for o in out)
lvl = collections.Counter(o['level'] for o in out)
budget = sum(o['budget_2026_27_cr'] or 0 for o in out)
meta = {
  "title": "Built-environment schemes extracted from The Schemes Register",
  "source": "urbanmorph/schemes release schemes-register-2026.12 (snapshot 2026-12-04), releases/schemes-register-2026.12/schemes.csv",
  "source_url": "https://india-schemes.pages.dev/releases#schemes-register-2026.12",
  "source_sha256": "dd7e2de1f3e8c3593c715602c5ed265645df886cf0218d5926feff88b059cbd0",
  "licence": "CC BY 4.0 (derived data); each upstream source keeps its own terms",
  "attribution": "The Schemes Register (github.com/urbanmorph/schemes), from myScheme, DBT Bharat, the Union Budget and Outcome Budget, CAG audit reports and state budget books",
  "method": "Keyword match on scheme name (plus construction-worker welfare board rows matched on the department field). The register's own sector field is not used as a filter because it is noisy (it places police medals and hostels under Housing & Shelter). Exclusions for warehouse, greenhouse, poly house, hostel, capacity building, awards, irrigation, vessels etc. Level: register level field; blank level rows from Union Budget, Outcome Budget or DBT are tagged Central, blank rows from CAG reports are tagged Unspecified. Categories are keyword-assigned, not hand-checked; a scheme can carry several. Budget is the register's budget_2026_27_cr field (Rs crore), present only where a budget source names the scheme; blank means not published in the register, not zero.",
  "rows_in_register": len(rows), "rows_extracted": len(out),
  "by_primary_category": dict(cnt), "by_level": dict(lvl),
  "budget_2026_27_cr_sum_where_published": round(budget, 2),
  "budget_rows_published": sum(1 for o in out if o['budget_2026_27_cr'] is not None),
  "honesty_flags": ["National Bamboo Mission rows are agriculture/forestry missions, kept as a materials-supply signal only.", "Keyword classification: expect some false positives and misses; review before publishing counts.",
                    "Budgets across central and state rows must not be summed as a national total: central CSS lines also fund state rows.",
                    "Register states that state-budget coverage is uneven (16 states read); counts per state are floors, not comparable rankings."],
}
def _nd(o):
    if isinstance(o, str): return o.replace("\u2014", " - ").replace("\u2013", " - ").replace("  ", " ")
    if isinstance(o, list): return [_nd(x) for x in o]
    if isinstance(o, dict): return {k: _nd(v) for k, v in o.items()}
    return o
meta["text_note"] = "Em-dashes and en-dashes in source text are replaced with a spaced hyphen."
out = _nd(out); json.dump({"meta": meta, "schemes": out}, open(f"{outdir}/schemes_built_env.json", "w"), ensure_ascii=False, indent=1)
with open(f"{outdir}/schemes_built_env.csv", "w", newline='', encoding='utf-8') as f:
    w = csv.DictWriter(f, fieldnames=list(out[0].keys())); w.writeheader()
    for o in out: w.writerow({**o, "categories": "; ".join(o['categories'])})
print(json.dumps(meta, indent=1))
