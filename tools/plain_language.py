#!/usr/bin/env python3
"""Plain-language pass over facts/*.json.

Rewrites only human-readable fields:
  title, takeaways, headline_stats label and note, chart title, x_label and
  note, table title and column headers, conflicts topic, gaps text.
Never touches values, units, dates, source fields, series data or table cells.

Each rule is (regex, first, later). In each string the first match becomes
`first`; later matches become `later` (None means same as first). Patterns use
lookarounds so a second run finds nothing new (idempotent).

Usage: python3 tools/plain_language.py [--dry]
"""
import glob
import json
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FACTS = os.path.join(ROOT, "facts")

B = r"(?<![\w(-])"     # not preceded by a word char, "(" or "-"
E = r"(?![\w)-])"      # not followed by a word char, ")" or "-"

# Lens titles (shown in Sources groups and tile links).
TITLES = {
    "carbon": "Carbon and emissions",
    "climate": "Climate risk",
    "codes": "Building codes and ratings",
    "commitments": "Promises and targets",
    "contech": "New building methods",
    "equity": "Who is left out",
    "finance": "Home loans",
    "futures": "Future options",
    "health": "Health at home",
    "housing": "Housing gap and quality",
    "institutions": "Who governs what",
    "market": "Property market",
    "money": "Money flows",
    "pioneers": "Pioneers and practitioners",
    "regional": "Regions and rebuilding",
    "safety": "Building safety",
    "schemes": "Government schemes",
    "selfbuilt": "Homes people build themselves",
    "windows": "Upcoming decisions",
    "workers": "Construction workers",
}

# Exact whole-string replacements (checked before the rules).
EXACT = {
    "Urban housing shortage (official, TG-12)": "Urban housing shortage, official 2012 estimate",
    "ASI centrally protected monuments": "Monuments protected by the Archaeological Survey of India (ASI)",
    "Construction workers given RPL, PMKVY 4.0": "Construction workers whose skills were certified (RPL), skills scheme PMKVY 4.0",
    "MtCO2e": "Emissions (million tonnes CO2e)",
    "Delhi TOD maximum FAR": "Delhi: most floor area allowed near transit (FAR)",
    "Delhi's 2026 TOD rules allow FAR 500 and reserve 65% for small homes.":
        "Delhi's 2026 rules for building near transit (TOD) allow a floor area ratio (FAR) of 500. They keep 65% for small homes.",
    "SVAMITVA villages drone-surveyed": "Villages drone-surveyed for property cards (SVAMITVA)",
    "SVAMITVA villages drone-surveyed, share": "Villages drone-surveyed for property cards (SVAMITVA), share",
    "NF: cumulative ECBC or ECSBC master trainers certified.":
        "NF: total master trainers certified for the building energy codes (ECBC or ECSBC).",
    "Labour Codes replaced the BOCW Acts on 21 November 2025; 2026 rules removed unions' cess complaint right.":
        "Labour Codes replaced the construction worker laws (BOCW Acts) on 21 November 2025. 2026 rules removed unions' right to complain about the cess.",
    "NAKSHA finished aerial survey in 145 of 150 pilot cities and plans 1,000.":
        "The urban land survey (NAKSHA) finished aerial survey in 145 of 150 pilot cities. It plans 1,000.",
    "Most PMAY-U 2.0 houses are self-built: BLC had 14.40 of 18.38 lakh sanctions.":
        "Most PMAY urban housing scheme 2.0 houses are self-built. Owner-led construction (BLC) had 14.40 of 18.38 lakh sanctions.",
}

R = [
    # housing schemes
    (B + r"PMAY-U" + E, "PMAY urban housing scheme", "PMAY urban"),
    (B + r"PMAY-G" + E, "PMAY rural housing scheme", "PMAY rural"),
    (B + r"PM-JANMAN" + r"(?![\w)-])(?! housing| tribal housing)", "PM-JANMAN tribal housing scheme", "PM-JANMAN"),
    (B + r"PVTGs" + E, "most vulnerable tribal groups (PVTGs)", "PVTGs"),
    (B + r"ARHC" + E, "affordable rental housing complexes (ARHC)", "ARHC"),
    (B + r"ARH" + E, "affordable rental housing (ARH)", "ARH"),
    (B + r"BLC" + r"(?![\w)-])(?! =)", "owner-led construction (BLC)", "BLC"),
    (B + r"AHP" + E, "affordable housing in partnership (AHP)", "AHP"),
    (B + r"LHP" + E, "showcase housing project (LHP)", "LHP"),
    (B + r"ISS" + E, "interest subsidy scheme (ISS)", "ISS"),
    (B + r"SWAMIH" + E, "stalled housing fund (SWAMIH)", "SWAMIH"),
    (B + r"LRS" + E, "plot legalisation scheme (LRS)", "LRS"),
    (B + r"UCF" + E, "urban challenge fund (UCF)", "UCF"),
    (B + r"PMUY" + E, "free cooking gas scheme (PMUY)", "PMUY"),
    # workers
    (B + r"BOCW Cess Act" + E, "construction worker welfare cess law", None),
    (B + r"BOCW Act" + E, "construction worker welfare law", None),
    (B + r"BOCW Welfare Cess Act" + E, "construction worker welfare cess law (BOCW)", None),
    (B + r"BOCW Acts" + E, "construction worker laws (BOCW Acts)", None),
    (B + r"BOCW welfare" + E, "construction worker welfare", None),
    (B + r"BOCW" + E, "construction worker welfare", None),
    (B + r"OSH Code" + E, "workplace safety code (OSH Code)", "OSH Code"),
    (B + r"OSH" + E, "workplace safety (OSH)", "OSH"),
    (B + r"MoLE" + E, "labour ministry", None),
    # codes and rules
    (B + r"ECSBC" + E, "energy and sustainable building code (ECSBC)", "ECSBC"),
    (B + r"ECBC" + E, "energy code for commercial buildings (ECBC)", "ECBC"),
    (B + r"Eco Niwas Samhita" + E, "energy code for homes (Eco Niwas Samhita)", "Eco Niwas Samhita"),
    (B + r"ENS" + E, "energy code for homes (ENS)", "ENS"),
    (B + r"NBCS 2026" + E, "national building standards (NBCS 2026)", "NBCS 2026"),
    (B + r"NBC 2016" + E, "national building code (NBC 2016)", "NBC 2016"),
    (B + r"BIS" + E, "Bureau of Indian Standards (BIS)", "BIS"),
    (B + r"BMTPC" + E, "building materials council (BMTPC)", "BMTPC"),
    (B + r"PACs" + E, "performance appraisal certificates", None),
    (B + r"PAC" + E, "performance appraisal certificate", None),
    (B + r"IGBC" + E, "Indian Green Building Council (IGBC)", "IGBC"),
    (B + r"GRIHA" + r"(?![\w)-])(?! rating| green rating)", "GRIHA green rating", "GRIHA"),
    (B + r"RERA" + E, "real estate regulator (RERA)", "RERA"),
    (B + r"CIRPs" + E, "insolvency cases", None),
    (B + r"BRSR" + E, "company sustainability filings (BRSR)", "BRSR"),
    (B + r"FAR" + E, "allowed floor area (FAR)", "FAR"),
    (B + r"FSI" + E, "allowed floor area (FSI)", "FSI"),
    (B + r"TOD" + E, "building near transit (TOD)", "TOD"),
    (B + r"EPR" + E, "producer responsibility (EPR)", "EPR"),
    # government bodies
    (B + r"ULBs" + E, "cities", None),
    (B + r"ULB" + E, "city government", None),
    (r"\b(1[56]th) FC\b", r"\1 Finance Commission", None),
    (B + r"MoHUA" + E, "housing and urban affairs ministry", None),
    (B + r"MoSPI" + E, "statistics ministry", None),
    (B + r"NHB" + E, "National Housing Bank", None),
    (r"(?<![\w(-])(?<!National )CAG" + E, "national auditor (CAG)", "CAG"),
    (B + r"NDMA" + E, "national disaster authority (NDMA)", "NDMA"),
    (B + r"CEA" + E, "Central Electricity Authority (CEA)", "CEA"),
    (B + r"COA" + E, "Council of Architecture (COA)", "COA"),
    (B + r"CPWD" + E, "central public works department (CPWD)", "CPWD"),
    (B + r"HLRN" + E, "Housing and Land Rights Network (HLRN)", "HLRN"),
    (B + r"NCDC" + E, "disease control centre (NCDC)", "NCDC"),
    # missions and programmes
    (B + r"AMRUT" + E, "urban infrastructure mission (AMRUT)", "AMRUT"),
    (B + r"JJM" + E, "rural tap water mission (JJM)", "JJM"),
    (B + r"SVAMITVA property cards" + E, "village property cards (SVAMITVA)", None),
    (B + r"SVAMITVA" + E, "village property cards (SVAMITVA)", "SVAMITVA"),
    (B + r"NAKSHA" + E, "urban land survey (NAKSHA)", "NAKSHA"),
    (B + r"RDSS" + E, "power grid upgrade scheme (RDSS)", "RDSS"),
    (B + r"FHTC" + E, "household tap connection (FHTC)", "FHTC"),
    (B + r"ICAP" + E, "India Cooling Action Plan (ICAP)", "ICAP"),
    (B + r"SAPCC" + E, "state climate action plan (SAPCC)", "SAPCC"),
    (B + r"LT-LEDS" + E, "long-term low-emission strategy (LT-LEDS)", "LT-LEDS"),
    (B + r"CCTS" + E, "carbon credit trading scheme (CCTS)", "CCTS"),
    (B + r"NDC" + E, "national climate pledge (NDC)", "NDC"),
    # finance
    # HFC near Kigali is the cooling gas, not a housing finance company
    (r"(?<=Kigali )HFC(?! \()", "HFC (cooling gas)", None),
    (r"(?<=India )HFC(?= phase-down)", "HFC (cooling gas)", None),
    (B + r"HFCs" + E, "housing finance companies", None),
    (B + r"HFC" + r"(?![\w)-])(?! \(cooling gas\))", "housing finance company", None),
    (B + r"AUM" + E, "loans outstanding", None),
    (B + r"DFI" + E, "development bank", None),
    (B + r"PSBs" + E, "public sector banks", None),
    (B + r"RRBs" + E, "regional rural banks", None),
    (r"(?<![\w(-])(?<![Cc]ompany )(?<!company-level )(?<!company-wise )(?<!Corporate )CSR(?![\w)-])", "company CSR", "CSR"),
    (B + r"BE is not", "A budget estimate (BE) is not", None),
    (r"\b(FY\d\d|\d{4}-\d\d) BE\b", r"\1 budget estimate", None),
    (r"\b(FY\d\d|\d{4}-\d\d) RE\b", r"\1 revised estimate", None),
    (B + r"RE incl\. hydro", "Renewables incl. hydro", None),
    (B + r"YoY" + E, "year on year", None),
    (B + r"MPCE" + E, "monthly spending per person (MPCE)", "MPCE"),
    # surveys
    (B + r"NSS( \d+(?:th)?(?: round)?(?: MIS)?)?" + E, r"national sample survey (NSS\1)", r"NSS\1"),
    (B + r"PLFS" + E, "labour force survey (PLFS)", "PLFS"),
    (B + r"(NFHS-[456])" + E, r"national family health survey (\1)", r"\1"),
    (B + r"HCES" + E, "household spending survey (HCES)", "HCES"),
    (B + r"UDISE\+?", "school data (UDISE+)", "UDISE+"),
    (B + r"ADSI" + E, "accidental deaths report (ADSI)", "ADSI"),
    (B + r"TG-12" + E, "2012 government estimate (TG-12)", "TG-12"),
    (r"\(ICRIER re-estimate\)", "(2018 re-estimate by ICRIER)", None),
    (B + r"NDRF" + E, "national disaster response fund (NDRF)", "NDRF"),
    (B + r"SDRF" + E, "state disaster response fund (SDRF)", "SDRF"),
    (B + r"SDMF" + E, "state disaster mitigation fund (SDMF)", "SDMF"),
    (B + r"NDMF" + E, "national disaster mitigation fund (NDMF)", "NDMF"),
    (B + r"CPI" + E, "consumer price index (CPI)", "CPI"),
    (B + r"NPA" + E, "bad loans (NPA)", "NPA"),
    (B + r"PSL" + E, "priority sector lending (PSL)", "PSL"),
    (B + r"EMI-to-income", "loan-payment-to-income", None),
    (r"(?<=\d )MT\b", "million tonnes", None),
    (B + r"DILRMP" + E, "land records programme (DILRMP)", "DILRMP"),
    (B + r"ULPIN" + E, "land parcel ID (ULPIN)", "ULPIN"),
    (B + r"MPD 2047" + E, "Delhi master plan 2047 (MPD)", None),
    (B + r"PGs" + E, "paying-guest homes (PGs)", "PGs"),
    (B + r"NOC" + E, "safety clearance (NOC)", "NOC"),
    (B + r"SBM-(?:Urban|U)" + E, "urban sanitation mission (SBM-U)", "SBM-U"),
    (B + r"PM-UDAY" + r"(?![\w)-])(?! colony)", "PM-UDAY colony ownership scheme", "PM-UDAY"),
    (r"\bH1 (FY\d\d)\b", r"first half of \1", None),
    (B + r"KPIs" + E, "targets", None),
    (B + r"CGWA" + E, "groundwater authority (CGWA)", "CGWA"),
    (B + r"IMGC" + E, "mortgage guarantee company (IMGC)", "IMGC"),
    (B + r"CRGFTLIH" + E, "low-income housing loan guarantee fund (CRGFTLIH)", "CRGFTLIH"),
    (B + r"UJALA" + E, "LED bulb scheme (UJALA)", "UJALA"),
    # materials, energy, climate
    (B + r"GHG" + E, "greenhouse gas", None),
    (B + r"MtCO2e" + E, "million tonnes CO2e", None),
    (B + r"LC3" + E, "low-carbon cement (LC3)", "LC3"),
    (B + r"C&D Waste Management" + E, "Construction and Demolition Waste Management", None),
    (B + r"C&D waste" + E, "construction and demolition waste", None),
    (B + r"C&D" + E, "construction and demolition waste", None),
    (B + r"TPD" + E, "tonnes per day", None),
    (B + r"ACs" + E, "air conditioners", None),
    (B + r"AC" + E, "air conditioner", None),
    (B + r"RWH" + E, "rainwater harvesting", None),
    (B + r"STP" + E, "sewage treatment plant (STP)", "STP"),
    (B + r"FSTPs" + E, "faecal sludge treatment plants", None),
    (B + r"MLD" + E, "million litres a day", None),
    (B + r"UHI" + E, "urban heat island", None),
    (B + r"WASH" + E, "water and sanitation", None),
    (B + r"GLOF" + E, "glacial lake flood (GLOF)", "GLOF"),
    (B + r"PDNA" + E, "post-disaster needs assessment (PDNA)", "PDNA"),
    (B + r"BIM" + E, "building information modelling (BIM)", "BIM"),
    (B + r"RCC" + E, "reinforced concrete (RCC)", "RCC"),
    (B + r"GIS master plans", "digital (GIS) master plans", None),
    (B + r"CWSN" + E, "children with special needs (CWSN)", "CWSN"),
]
# Plain swaps (later is None) also apply inside brackets: "(about 15 MtCO2e)".
B2, E2 = r"(?<![\w-])", r"(?![\w-])"
RULES = [(re.compile(p if l is not None else p.replace(B, B2).replace(E, E2)), f, l) for p, f, l in R]

# Fix articles broken by a replacement ("an housing", "a air").
ART1 = re.compile(r"\b([Aa])n (?=(housing|city|cities|construction|national|company|development|labour|building|village|real|rural|plot|showcase|stalled|school|disease|public|million|monthly|digital|glacial|post|producer|long|carbon|household|central|reinforced|children|workplace|regional|free|power|tonnes|year|low|most|PMAY|Bureau|Council|Central|Housing|Indian|India|GRIHA)\b)")
ART2 = re.compile(r"\b([Aa]) (?=(air|energy|urban|affordable|owner|interest|accidental)\b)")


def plain(s):
    if not isinstance(s, str) or not s:
        return s
    if s in EXACT:
        return EXACT[s]
    out = s
    for rx, first, later in RULES:
        n = [0]

        def sub(m, first=first, later=later):
            n[0] += 1
            # already introduced earlier in the string, as "(ACR"
            seen = "(" + m.group(0) in m.string
            use_first = n[0] == 1 and not seen
            rep = m.expand(first if use_first or later is None else later)
            before = m.string[:m.start()]
            # sentence start: capitalise the replacement
            if (before == "" or before.endswith(". ")) and rep[:1].islower():
                rep = rep[0].upper() + rep[1:]
            return rep
        new = rx.sub(sub, out)
        if new != out:
            out = new
    if out != s:
        out = re.sub(r"\b(\w+) \1\b", r"\1", out)  # never double a word
        out = ART1.sub(r"\1", out)
        out = ART2.sub(r"\1n ", out)
        if s[:1].isupper() and out[:1].islower():
            out = out[0].upper() + out[1:]
    return out


def walk(d):
    changed = []

    def do(obj, key):
        old = obj.get(key)
        new = plain(old)
        if new != old:
            obj[key] = new
            changed.append((old, new))

    lens = d.get("lens")
    if lens in TITLES and d.get("title") != TITLES[lens]:
        changed.append((d["title"], TITLES[lens]))
        d["title"] = TITLES[lens]
    for i, t in enumerate(d.get("takeaways") or []):
        n = plain(t)
        if n != t:
            d["takeaways"][i] = n
            changed.append((t, n))
    for s in d.get("headline_stats") or []:
        do(s, "label")
        do(s, "note")
    for c in d.get("charts") or []:
        for k in ("title", "x_label", "note"):
            do(c, k)
    for t in d.get("tables") or []:
        do(t, "title")
        cols = t.get("columns") or []
        for i, c in enumerate(cols):
            n = plain(c)
            if n != c:
                cols[i] = n
                changed.append((c, n))
    for c in d.get("conflicts") or []:
        do(c, "topic")
    for i, g in enumerate(d.get("gaps") or []):
        n = plain(g)
        if n != g:
            d["gaps"][i] = n
            changed.append((g, n))
    return changed


def main():
    dry = "--dry" in sys.argv
    total = 0
    for path in sorted(glob.glob(os.path.join(FACTS, "*.json"))):
        with open(path, encoding="utf-8") as fh:
            raw = fh.read()
        d = json.loads(raw)
        # keep each file's own layout so the diff shows only text changes
        indent = 1 if raw.startswith('{\n "') else 2
        nl = "\n" if raw.endswith("\n") else ""
        ch = walk(d)
        total += len(ch)
        for old, new in ch:
            print("%s\n  - %s\n  + %s" % (os.path.basename(path), old, new))
        if ch and not dry:
            with open(path, "w", encoding="utf-8") as fh:
                fh.write(json.dumps(d, ensure_ascii=False, indent=indent) + nl)
    print("labels changed: %d" % total)


if __name__ == "__main__":
    main()
