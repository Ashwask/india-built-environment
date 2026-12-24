import csv, json, sys, collections
src, out = sys.argv[1], sys.argv[2]
rows = list(csv.DictReader(open(src, newline='', encoding='utf-8')))
def num(x):
    try: return float(x)
    except (TypeError, ValueError): return 0.0
SECT = ["Slum Area Development", "Rural Development Projects", "Environmental Sustainability", "Sanitation", "Setting Up Homes And Hostels For Women"]
CORE = SECT[:3]
NONSTATE = {"Pan India", "Pan India (Other Centralized Funds)", "Not Mentioned"}
NAME = {"Andaman And Nicobar Islands": "Andaman and Nicobar Islands", "Jammu And Kashmir": "Jammu and Kashmir", "The Dadra And Nagar Haveli And Daman And Diu": "Dadra and Nagar Haveli and Daman and Diu"}
years = sorted({r['financial_year'] for r in rows})
st = collections.defaultdict(lambda: collections.defaultdict(lambda: collections.defaultdict(float)))  # state->sector->fy
st_all = collections.defaultdict(lambda: collections.defaultdict(float))
nat = collections.defaultdict(lambda: collections.defaultdict(float))  # sector->fy (all geographies)
nat_all = collections.defaultdict(float)
nonstate = collections.defaultdict(lambda: collections.defaultdict(float))
psu = collections.defaultdict(float); tot = collections.defaultdict(float)
for r in rows:
    a = num(r['amount_spent_psu_in_cr']) + num(r['amount_spent_non_psu_in_cr'])
    fy, s, sec = r['financial_year'], r['state_name'], r['development_sector']
    nat_all[fy] += a
    if sec in SECT:
        nat[sec][fy] += a; psu[sec] += num(r['amount_spent_psu_in_cr']); tot[sec] += a
    if s in NONSTATE:
        if sec in SECT: nonstate[sec][s] += a
        continue
    s = NAME.get(s, s)
    st_all[s][fy] += a
    if sec in SECT: st[s][sec][fy] += a
R = lambda x: round(x, 2)
states = {}
for s in sorted(st_all):
    allt = sum(st_all[s].values())
    e = {"all_sectors_total": R(allt), "all_sectors_by_year": {y: R(st_all[s][y]) for y in years}, "sectors": {}}
    for sec in SECT:
        by = {y: R(st[s][sec][y]) for y in years}
        t = sum(st[s][sec].values())
        e["sectors"][sec] = {"total": R(t), "by_year": by}
    core = sum(e["sectors"][c]["total"] for c in CORE)
    e["core_built_env_total"] = R(core)
    e["core_share_of_state_csr_pct"] = R(100 * core / allt) if allt else None
    states[s] = e
national = {sec: {"total": R(sum(nat[sec].values())), "by_year": {y: R(nat[sec][y]) for y in years}, "psu_share_pct": R(100 * psu[sec] / tot[sec]) if tot[sec] else None,
                  "not_state_attributed": {k: R(v) for k, v in nonstate[sec].items()}} for sec in SECT}
meta = {
  "title": "CSR spend in built-environment-relevant development sectors, by state and year",
  "unit": "INR crore, amount spent (PSU + non-PSU)",
  "years": years,
  "source": "MCA National CSR Portal data (MCA Corporate Data Management cell) as republished by India Data Portal (ISB Bharti Institute), resource 'CSR Expenditure: District and Sector Wise (MCA CDM)', last modified 2026-11-26",
  "source_url": "https://ckan.indiadataportal.com/dataset/corporate-social-responsibility-csr",
  "resource_url": "https://ckan.indiadataportal.com/dataset/2674413e-58f1-4eea-baa9-34d6627b6ef1/resource/7edfac22-5501-4763-988b-9f2cb1021a83/download/csr-expenditure-district-and-sector-wise-mca-cdm.csv",
  "resource_sha256": "c49d349435f4a0faced19ba9cb37684b7f6253b240bd43a82b8e1ddecaacdd28",
  "licence": "Open Data Commons Attribution (ODC-By), per the India Data Portal CKAN package",
  "retrieved": "2026-12-24",
  "pipeline_origin": "Same source and method as Ashwask/himalaya-landscape scripts/fetch_csr.py (which filters to 149 IHR districts); this file re-reads the same public CSV for all states. csr.gov.in itself returns HTTP 403 to scripted clients and was not scraped.",
  "sectors_requested_vs_available": {
    "Slum Area Development": "present (MCA sector)",
    "Housing": "NOT a development sector in the MCA CDM data; no housing CSR figure exists in this source. Closest MCA sectors are 'Slum Area Development' and 'Setting Up Homes And Hostels For Women' (included here, flagged as not housing).",
    "Rural Development Projects": "present (MCA sector; broad, mostly not buildings)",
    "Environmental Sustainability": "present (MCA sector; broad, mostly not buildings)",
  },
  "core_sectors": CORE,
  "context_sectors": ["Sanitation", "Setting Up Homes And Hostels For Women"],
  "national_all_sectors_by_year": {y: R(nat_all[y]) for y in years},
  "honesty_flags": [
    "Attribution changes over time: spend tagged Pan India or Not Mentioned (no state) was 30 to 46% of the total in 2014-15 to 2020-21 but only about 4% in 2024-25 (Rs 1,607 cr of Rs 40,794 cr). State-level growth across years therefore mixes real growth with a reporting change; compare states within a year, not one state across years, unless this is stated.", "Check the 2024-25 figures against the MCA portal before quoting them as final: the year is the most recent in the release (last modified 2026-11-26) and filings for it may still be revised.",
    "State figures exclude spend tagged 'Pan India', 'Pan India (Other Centralized Funds)' or 'Not Mentioned'; these are reported per sector under national.*.not_state_attributed and are a large share of the total.",
    "Sector tags are self-reported by companies in MCA filings; 'Rural Development Projects' and 'Environmental Sustainability' are broad and mostly not about buildings. Use them as context, not as built-environment spend.",
    "Amounts are rounded to 2 decimals; small sums may not add exactly.",
  ],
}
json.dump({"meta": meta, "national": national, "states": states}, open(out, 'w'), ensure_ascii=False, indent=1)
print(json.dumps(meta['national_all_sectors_by_year']))
for sec in SECT: print(sec, national[sec]['total'], national[sec]['by_year']['2023-24'], national[sec]['not_state_attributed'])
top = sorted(states.items(), key=lambda kv: -kv[1]['sectors']['Slum Area Development']['total'])[:8]
print('slum top', [(k, v['sectors']['Slum Area Development']['total']) for k, v in top]); print(len(states))
