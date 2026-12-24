#!/usr/bin/env python3
"""Build index.html for the India Built Environment dashboard.

Reads facts/*.json (any lens present) and data/*, merges them into one model,
pre-projects the state boundaries to SVG paths, inlines everything into
template.html and writes index.html. No network access.

Checks (build fails on any of these):
  * em-dash or en-dash anywhere in index.html (dash guard)
  * a source chip id that does not resolve to an entry in the Sources tab
  * tab count not equal to the TABS list, or a lens not in exactly one tab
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

# Navigation: one row of tabs. Each tab is one page made of sections, one
# section per lens. Special views are named with a leading "@". Lenses found
# in facts/ but not listed here go to an extra "More" tab (with a warning).
TABS = [
    ("start", "Start here", "@start", [("The big picture", ["futures", "global"])]),
    ("map", "Map", "@states", []),
    ("building", "Building", None, [
        ("Residential", ["housing", "selfbuilt", "rental", "equity", "health", "wash"]),
        ("Commercial and public", ["commoffice", "commother", "commenergy", "public"]),
        ("People who build", ["workers", "safety", "skills", "education"]),
    ]),
    ("materials", "Materials", None, [("Materials", ["materials", "matfinance", "contech"])]),
    ("climate", "Climate", None, [("Climate", ["carbon", "energy", "heat", "climate", "regional"])]),
    ("rules", "Rules", None, [("Rules", ["institutions", "stategov", "schemes", "codes", "land", "windows"])]),
    ("money", "Money", None, [("Money", ["money", "finance", "market", "commitments"])]),
    ("who", "Who's involved", "@actors", [("Pioneers", ["pioneers"])]),
    ("sources", "Sources", "@sources", []),
]
SPECIAL = {"@start": "start", "@states": "states", "@actors": "actors", "@sources": "sources"}
# Old hash routes that now point somewhere else.
REDIRECTS = {"overview": "start", "states": "map", "actors": "who", "people": "building", "gov": "rules", "world": "start"}

# One line per tab for the "What each tab answers" list on Start here.
TAB_BLURBS = {
    "start": "The eight things to know first, and the big picture.",
    "map": "How states compare on homes, water, money and more.",
    "building": "Homes, offices, shops, warehouses, data centres and public buildings, and the people who build them.",
    "materials": "What buildings are made of, who pays for better materials, and new building methods.",
    "climate": "How buildings add to climate change, and how climate harms buildings.",
    "rules": "Who is in charge, what schemes deliver, and which rules apply.",
    "money": "Where the money comes from, who lends, what sells, and what was promised.",
    "who": "The organisations that work on India's buildings, and the pioneers.",
    "sources": "Every source on this page, listed once, and the words we use.",
}

# Each lens section opens with a plain question and a short plain answer.
QUESTIONS = {
    "housing": "Is there enough housing, and is it good enough?",
    "equity": "Who is left out?",
    "rental": "What about people who rent?",
    "selfbuilt": "Who builds India's homes?",
    "health": "Are homes healthy?",
    "wash": "Do homes have water and toilets?",
    "public": "What state are schools, clinics and public buildings in?",
    "money": "Where does the money come from and go?",
    "finance": "Can people get home loans?",
    "market": "What do developers build and sell?",
    "institutions": "Who is in charge of what?",
    "stategov": "How do states and cities run things, and how does money reach them?",
    "schemes": "What do government schemes deliver?",
    "codes": "Which rules exist, and are they used?",
    "land": "How is land planned and recorded?",
    "materials": "What are buildings made of?",
    "carbon": "How much do buildings pollute?",
    "matfinance": "Who pays for better materials, and does it pay off?",
    "commoffice": "How big is the office market, and who owns it?",
    "commother": "What about shops, warehouses, hotels and data centres?",
    "commenergy": "How much energy do commercial buildings use?",
    "contech": "Is construction modernising?",
    "workers": "Are construction workers protected?",
    "safety": "Are buildings and sites safe?",
    "skills": "Are there enough skilled people?",
    "education": "How are architects trained?",
    "climate": "How does climate damage buildings?",
    "energy": "How much energy do buildings use?",
    "heat": "How hot are homes and cities getting?",
    "regional": "How do regions and disasters differ?",
    "windows": "What decisions are coming up?",
    "commitments": "What has been promised?",
    "futures": "What will the next decades look like?",
    "global": "How does India compare?",
    "pioneers": "Who has shown other ways to build?",
}

# Plain answers, rewritten from each lens's first takeaways (same figures).
ANSWERS = {
    "housing": "The only official shortage count is from 2012: 18.78 million urban and 43.12 million rural homes. Most of the urban gap is crowded homes.",
    "equity": "Most PMAY rural houses in women's names are joint titles. Women alone hold about one in four.",
    "rental": "About one in three urban households rented in 2018. Most had no written contract.",
    "selfbuilt": "No current official figure counts self-built homes. In 2018, 84.8% of households that built or bought a home used their own money. Many also used other sources.",
    "health": "The last national clean cooking figure is 58.6%, from 2019-21. The newest national health survey dropped this question.",
    "wash": "Rural tap coverage reached 82.75% by December 2026. In 2024, only 76% of tap connections fully worked.",
    "public": "India has 14.7 lakh schools. Only 36.8% have toilets for disabled children.",
    "money": "The PMAY urban housing scheme spent only Rs 5,865 crore in FY25. Since FY18 it has spent 34% less than its budget, on average.",
    "finance": "Home loans reached Rs 40.42 lakh crore in August 2026. Banks hold about 81%. Housing finance companies hold about 19%.",
    "market": "28 listed developers sold about Rs 1.95 lakh crore of homes in FY26. In the top 7 cities, sales fell 14% in 2025.",
    "institutions": "The Union, State and Concurrent lists do not name housing or town planning. Urban planning is a city function, and rural housing a panchayat function. Land, local government and water are State subjects.",
    "stategov": "Central money goes to a state account first. Then it goes to cities, agencies or households.",
    "schemes": "The PMAY urban housing scheme sanctioned 129.21 lakh houses. It completed 100.87 lakh by 14 Dec 2026.",
    "codes": "In April 2026, the National Building Construction Standards (NBCS) 2026 replaced the 2016 code. Reports call them voluntary.",
    "land": "Only 2,216 of 7,933 towns had an approved master plan in 2021. Nobody has counted again since.",
    "materials": "India made about 450 million tonnes of cement in FY25. Housing and construction use about 43% of India's steel.",
    "carbon": "Buildings cause about 30% of India's greenhouse gas emissions, including cooking. Running buildings and making materials each cause about half.",
    "matfinance": "States reward green ratings, not low-carbon materials. Foreign green home loan lines reached buyers after homes were built. In one line, only 2.4% of borrowers had a verified rate cut.",
    "commoffice": "Top 7 cities have about 952 million sq ft of Grade A offices (JLL). Leasing from January to September 2026 was the highest for any nine months.",
    "commother": "Data centres have about 1.6 to 1.8 GW of operating capacity. Estimates of new capacity range from about 3.9 GW (to 2030) to 8.3 GW (all announced projects).",
    "commenergy": "Commercial buildings use about 8% of grid power. A green label does not prove low energy use: a 2014 study of 50 rated buildings found half underperformed.",
    "contech": "Factory-made (precast) building is only about 1 to 2% of construction. This is a plant supplier's own estimate.",
    "workers": "Construction employs about 12% of India's workers, about 70 to 71 million people. Welfare boards spent only Rs 68,166 crore of Rs 1,18,060 crore collected.",
    "safety": "Structure collapses killed 1,525 people in 2024. Homes caused 988 of these deaths.",
    "skills": "State town planning departments had up to 42% of 3,945 posts empty in 2021.",
    "education": "The architects' council charts show 91,519 architects, and 46% are women. Only about 2% work for government.",
    "climate": "Disasters damaged 3.70 lakh houses in 2024-25. That is about three times the 2023-24 count.",
    "energy": "Homes used about 24% of India's electricity in 2023-24. Shops and offices used about 8%.",
    "heat": "2024 was India's warmest year on record, with 536 heatwave days in summer. Agencies count heat deaths in different ways.",
    "regional": "One survey asked 434 Gujarat families after the 2001 earthquake. Of families who rebuilt their own homes, 93.3% were satisfied. In contractor-built relocation, 22.8% were.",
    "windows": "The 16th Finance Commission gives cities Rs 3,56,257 crore for 2026 to 2031. Its grants set no housing, building or energy code condition.",
    "commitments": "The register has 60 rows, including 6 placeholders and one pledge India did not sign. 55 rows have no published progress status.",
    "futures": "Official projections put urban India at 594 million people, about 39%, by 2036. Most buildings India will have by 2070 are not built yet.",
    "global": "Indians have about 13 square metres of home per person. People in China had about 40 in 2022.",
    "pioneers": "Baker, Doshi, Correa and Didi Contractor laid the base for low-cost, local building. Earth and bamboo groups have built thousands of homes.",
}

# Key charts shown open in each section (the rest go in "See all figures").
# Stat tiles: the first KEY_STATS headline stats are shown open.
KEY_CHARTS = {
    "housing": ["housing-c1", "housing-c4"], "equity": ["equity-c2", "equity-c9"],
    "rental": ["rental-c1", "rental-c2"], "selfbuilt": ["selfbuilt-c1", "selfbuilt-c3"],
    "health": ["health-c4", "health-c1"], "wash": ["wash-c1", "wash-c2"],
    "public": ["public-c1", "public-c4"], "money": ["money-c2", "money-c1"],
    "finance": ["finance-c1", "finance-c3"], "market": ["market-c2", "market-c4"],
    "institutions": ["institutions-c3", "institutions-c1"], "stategov": ["stategov-c1", "stategov-c2"], "schemes": ["schemes-c1", "schemes-c7"],
    "codes": ["codes-c1", "codes-c3"], "land": ["land-c1", "land-c3"],
    "materials": ["materials-c1", "materials-c2"], "carbon": ["carbon-c7", "carbon-c1"],
    "matfinance": ["matfinance-c1", "matfinance-c3"], "commoffice": ["commoffice-c3", "commoffice-c1"], "commother": ["commother-c4", "commother-c1"], "commenergy": ["commenergy-c1", "commenergy-c4"], "contech": ["contech-c1", "contech-c3"], "workers": ["workers-c1", "workers-c4"],
    "safety": ["safety-c1", "safety-c2"], "skills": ["skills-c5", "skills-c2"],
    "education": ["education-c3", "education-c1"], "climate": ["climate-c1", "climate-c3"],
    "energy": ["energy-c1", "energy-c2"], "heat": ["heat-c1", "heat-c4"],
    "regional": ["regional-c1", "regional-c2"], "windows": ["windows-c1", "windows-c2"],
    "commitments": ["commitments-c2", "commitments-c3"], "futures": ["futures-c1", "futures-c3"],
    "global": ["global-c1", "global-c5"], "pioneers": ["pioneers-c2", "pioneers-c1"],
}
KEY_STATS = 3
OUT_OF_SCOPE = {"transport", "mobility"}

# Start here: plain findings for a first-time reader. Each finding shows
# sourced stat tiles from the lens files and links to its section.
START = [
    ("Most buildings India needs are not built yet.",
     "Choices made now on design, materials and rules will last for decades.",
     ["carbon-s5"], "futures"),
    ("Most families pay for their homes themselves.",
     "Few use bank loans. Small loans for building in stages are hard to get.",
     ["selfbuilt-s2", "selfbuilt-s3"], "selfbuilt"),
    ("A brick-and-concrete (pucca) house is often not a decent home.",
     "Many pucca homes lack a kitchen, toilet, bathroom or drain.",
     ["housing-s7"], "housing"),
    ("New homes in big cities target richer buyers.",
     "Anarock says homes under Rs 40 lakh were about 40% of new launches in 2019. In 2025 and 2026 they were 12% to 16%.",
     ["market-s6"], "market"),
    ("Buildings are a large source of emissions.",
     "Running buildings and making cement, steel and bricks each add about half.",
     ["carbon-s2", "carbon-s3", "carbon-s4"], "carbon"),
    ("The newest building rules are not in force yet.",
     "No state is confirmed to have notified the 2024 energy codes. Most states use the older 2017 code. Reports say the 2026 building standards are advisory.",
     ["codes-s5", "codes-s4", "codes-s2"], "codes"),
    ("Money for construction workers is not reaching them.",
     "Welfare boards hold a large unspent balance from the construction worker cess.",
     ["workers-s5"], "workers"),
    ("Company CSR barely reaches slum areas.",
     "Company CSR spending on slum areas is tiny next to total CSR of Rs 34,909 crore in FY24.",
     ["money-s13"], "money"),
]

# Display overrides for big-number spots (hero tiles, findings, section anchors).
# They change only how a stat is shown; the facts value and source stay as is.
DISPLAY = {
    "codes-s2": {"display_value": "Reported voluntary", "display_unit": "",
                 "display_label": "National Building Construction Standards (NBCS) 2026. Secondary report; BIS text not seen. West Bengal ordered their use. TERI calls the data centre annex a mandate."},
    "codes-s4": {"display_value": "24 to 27", "display_unit": "states/UTs",
                 "display_label": "States/UTs that notified the older 2017 energy code (ECBC 2017). BEE's newest count is 27."},
}

# Words used: short forms that stay on the page, shown on the Sources tab.
GLOSSARY = [
    ("NF", "Not found. We looked for the figure in public sources and did not find it."),
    ("PMAY", "Pradhan Mantri Awas Yojana, the national housing scheme. It has an urban part and a rural part."),
    ("CSR", "Corporate social responsibility. By law, large companies spend part of their profit on social causes."),
    ("RERA", "The real estate regulator set up by states under the 2016 real estate law. Most states and UTs have one."),
    ("NCRB", "National Crime Records Bureau. It also publishes data on accidental deaths."),
    ("NITI Aayog", "The national government's policy think tank."),
    ("PRS", "PRS Legislative Research, an independent group that tracks budgets and laws."),
    ("PIB", "Press Information Bureau, the national government's press office."),
    ("RBI", "Reserve Bank of India, the central bank."),
    ("HUDCO", "Housing and Urban Development Corporation, a public lender for housing and city projects."),
    ("SDG", "Sustainable Development Goals, the United Nations goals for 2030."),
    ("FY", "Financial year, April to March. FY26 runs from April 2025 to March 2026."),
    ("Lakh and crore", "One lakh is 100,000. One crore is 10 million."),
    ("CO2e", "Carbon dioxide equivalent. It counts all greenhouse gases as if they were CO2."),
    ("Pucca and kutcha", "A pucca house has walls and roof of brick, stone or concrete. A kutcha house uses mud, thatch or bamboo."),
    ("Budget and revised estimate", "The budget estimate is the plan at the start of the year. The revised estimate is the mid-year update. Actual is what was really spent. It is published about two years later."),
    ("Embodied carbon", "Emissions from making materials and building, before anyone moves in."),
    ("GW, MW and TWh", "Units of power and energy. One gigawatt (GW) is 1,000 megawatts (MW). TWh is a terawatt-hour of electricity."),
    ("Q1 to Q4 and H1", "Quarters and the first half of a year. Q2 2026 means April to June 2026. Q1 FY27 means April to June 2026 (financial year quarters)."),
    ("Scope 1 and 2", "A company's own emissions (Scope 1) and emissions from the power it buys (Scope 2)."),
    ("Union and State", "Union means the national government. State means a state government."),
    ("MTPA and Mt", "Million tonnes per annum (a year), a unit of plant capacity. Mt means million tonnes."),
    ("MtCO2e", "Million tonnes of carbon dioxide equivalent."),
    ("AAC", "Autoclaved aerated concrete, a light, factory-made block."),
    ("CSEB", "Compressed stabilised earth block, an earth block pressed with a little cement or lime."),
    ("GFRG", "Glass fibre reinforced gypsum, a factory-made wall panel."),
    ("SCMs", "Supplementary cementitious materials, such as fly ash and slag. They replace part of the clinker in cement."),
    ("CCUS", "Carbon capture, utilisation and storage. It catches CO2 at a plant and uses or stores it."),
    ("CCTS", "Carbon Credit Trading Scheme, India's carbon market."),
    ("FSI and FAR", "Floor space index and floor area ratio. Both mean the floor area allowed per unit of plot area."),
    ("TPD", "Tonnes per day."),
    ("HFC", "Two meanings. In cooling, a hydrofluorocarbon gas used in air conditioners; it warms the climate strongly. In lending, a housing finance company, a non-bank home lender."),
    ("ULB", "Urban local body, a city or town government."),
    ("MoHUA, MoRD and MNRE", "The national ministries of Housing and Urban Affairs, Rural Development, and New and Renewable Energy."),
    ("BIS", "Bureau of Indian Standards, the national standards body. It publishes the national building code."),
    ("ECBC and ECSBC", "Energy Conservation Building Code (2017) and its 2024 successor, the Energy Conservation and Sustainable Building Code. They bind only after a state notifies them."),
    ("CAG", "Comptroller and Auditor General of India, the constitutional auditor."),
    ("CIRP", "Corporate insolvency resolution process, an insolvency case against a company."),
    ("DFI", "Development finance institution, a public lender for long-term projects."),
    ("PSB, RRB and SFB", "Public sector bank, regional rural bank and small finance bank."),
    ("NCD and ECB", "Non-convertible debenture (a bond) and external commercial borrowing (a loan from abroad)."),
    ("PSL", "Priority sector lending. Banks must lend a set share to sectors such as small housing loans."),
    ("EPR", "Extended producer responsibility. Producers must recycle or reuse a share of their waste."),
    ("NAC", "National Advisory Committee. It approves Urban Challenge Fund projects."),
    ("MRTS", "Mass rapid transit system (metro rail). Transport is out of scope here."),
    ("SDRF and NDRF", "State and National Disaster Response Funds. They pay for relief after disasters."),
    ("PVTG", "Particularly vulnerable tribal group, a government category for the most at-risk tribal communities."),
    ("IGBC", "Indian Green Building Council, a private green building rating body."),
    ("Grade A", "Top-quality office space with modern services. Property agencies each define it in their own way."),
    ("BLC, AHP, ISS and ARH", "The four parts of PMAY urban 2.0: owner-led building (beneficiary-led construction), partnership projects, interest subsidy and affordable rental housing."),
    ("ARHC", "Affordable rental housing complexes, a rental scheme for urban migrants and the poor."),
    ("CSMC", "Central Sanctioning and Monitoring Committee. It approves PMAY urban projects."),
    ("CWSN", "Children with special needs. A CWSN toilet is a toilet that disabled children can use."),
    ("LRS", "Layout regularisation scheme. It makes unapproved plots and layouts legal for a fee."),
    ("CDMA and HMDA", "Commissioner and Director of Municipal Administration, and Hyderabad Metropolitan Development Authority (Telangana)."),
    ("lpcd", "Litres per person per day, a unit of water supply."),
    ("FA 2024", "Functionality Assessment 2024, a national survey of whether rural taps work."),
    ("RPL", "Recognition of prior learning. It certifies skills that workers learned on the job."),
    ("MHT", "Mahila Housing Trust, a non-profit that works on housing for poor women."),
    ("VVGNLI", "V.V. Giri National Labour Institute, the national labour research institute."),
    ("SNA and SNA-SPARSH", "State Nodal Agency, the state account that receives central scheme money. SNA-SPARSH releases it just in time."),
    ("SDA", "State Designated Agency. It runs the energy conservation law in a state."),
    ("DISCOM", "Electricity distribution company. It runs meters, connections and rooftop solar approvals."),
    ("SBM-U, AMRUT and JJM", "Urban sanitation mission, urban water and sewerage mission, and the rural tap water mission (Jal Jeevan Mission)."),
    ("BEE", "Bureau of Energy Efficiency, the national agency for energy codes and labels."),
    ("REIT", "Real estate investment trust. It owns rented buildings, such as offices and malls, and is listed on the stock market."),
    ("msf", "Million square feet, a unit of floor area."),
    ("GRIHA, LEED and EDGE", "Green building ratings. GRIHA is India's national rating. LEED (from the US) and EDGE (from IFC, part of the World Bank group) are international ratings."),
    ("LC3", "Limestone calcined clay cement. It uses less clinker than ordinary cement, so it emits less CO2."),
    ("RCC", "Reinforced cement concrete, concrete with steel bars inside. Most new Indian buildings use an RCC frame."),
    ("kWh and kWh/m2", "Kilowatt-hour, a unit of electricity. kWh per m2 a year measures how much energy a building uses for each square metre of floor."),
    ("BRSR", "Business Responsibility and Sustainability Report. Large listed companies must publish it each year."),
    ("PE", "Private equity, money from investment funds that buy stakes in companies or property."),
    ("bps", "Basis points. One basis point is one hundredth of a percentage point (0.01%)."),
    ("O+M", "Operations and maintenance. A LEED O+M rating covers how an existing building is run."),
    ("GCC", "Global capability centre, an office in India that a foreign company runs for its own work."),
    ("Flex space", "Offices rented by the seat or for short terms, run by co-working operators."),
    ("EMI", "Equated monthly instalment, the fixed monthly payment on a loan."),
    ("PUE and WUE", "Power usage effectiveness and water usage effectiveness. They show how much power or water a data centre uses for each unit of computing power."),
    ("SEEI", "State Energy Efficiency Index, BEE's yearly ranking of states."),
    ("NOI", "Net operating income, the rent a building earns after running costs."),
    ("ADR", "Average daily rate, the average price of a hotel room per night."),
    ("BOCW", "Building and Other Construction Workers. Under the 1996 BOCW laws, each state has a welfare board funded by a cess on construction."),
    ("DBT", "Direct benefit transfer. The government pays money straight into a person's bank account."),
    ("PFMS and AwaasSoft", "PFMS is the Public Financial Management System that tracks central payments. AwaasSoft is the online system for the PMAY rural housing scheme."),
    ("CFA", "Central financial assistance, the subsidy the national government pays under a scheme."),
    ("NPIA", "National Programme Implementation Agency. REC Ltd is the NPIA for PM Surya Ghar."),
    ("SLSMC", "State Level Sanctioning and Monitoring Committee. It approves PMAY urban projects in a state."),
    ("SHPSC", "State High Powered Steering Committee, chaired by the Chief Secretary. It recommends AMRUT state water plans."),
    ("NARC", "National Advisory and Review Committee. It approves state action plans under the urban sanitation mission (SBM-U)."),
    ("TPQMA", "Third party quality monitoring agency. It checks the quality of PMAY urban houses."),
    ("SDMA", "State Disaster Management Authority."),
    ("PM-JANMAN", "A national mission for particularly vulnerable tribal groups (PVTGs). It includes houses under the PMAY rural scheme."),
    ("Parastatal", "A government agency that works outside the city government, such as a development authority or a water board."),
    ("Lintel stage", "The building stage when walls reach the top of doors and windows. PMAY pays an instalment at this stage."),
    ("PMAY-U and PMAY-G", "The urban (PMAY-U) and rural (PMAY-G, Gramin) parts of the national housing scheme."),
    ("GST", "Goods and Services Tax, the national tax on the sale of goods and services."),
    ("NHB", "National Housing Bank. It refinances home lenders and publishes housing price data."),
    ("GDP", "Gross domestic product, the value of everything an economy produces in a year."),
    ("MCA and CDM", "MCA is the Ministry of Corporate Affairs. It runs the national CSR portal. Its Corporate Data Management (CDM) cell publishes the CSR data. In carbon markets, CDM also means the Clean Development Mechanism of the Kyoto Protocol."),
    ("NBC and NBCS", "National Building Code of India (2016), replaced in 2026 by the National Building Construction Standards (NBCS 2026)."),
    ("EAC-PM", "Economic Advisory Council to the Prime Minister."),
    ("PMKVY", "Pradhan Mantri Kaushal Vikas Yojana, the national skills training scheme."),
    ("MHA", "Ministry of Home Affairs. It also oversees disaster management."),
    ("NGT", "National Green Tribunal, the court for environment cases."),
    ("EWS", "Economically weaker section, a low-income group that housing schemes target."),
    ("IS", "Indian Standard, a standard published by BIS (for example IS 1893 for earthquake design)."),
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
    u = re.sub(r"^([^/]+)/amp/", r"\1/", u)  # AMP copy of the same article
    u = re.sub(r"\?(?:reg|lang)=\d+&", "?", u)  # PIB region and language params
    u = re.sub(r"[&?](?:reg|lang)=\d+", "", u)
    return u.rstrip("/").lower()


# Different URLs for the same document: alternate (normalised) -> canonical (normalised).
SAME_DOC = {
    "iea.org/reports/india-energy-outlook-2021":
        "iea.blob.core.windows.net/assets/1de6d91e-e23f-4e02-b1fb-51fdd6283b22/india_energy_outlook_2021.pdf",
    "aeee.in": "aeee.in/wp-content/uploads/2024/08/life-cycle-assessment-of-carbon-emissions.pdf",
    "ceda.ashoka.edu.in/how-many-indians-live-in-a-pucca-house-with-basic-amenities":
        "ceda.ifre.org.in/how-many-indians-live-in-a-pucca-house-with-basic-amenities",
    "mohua.gov.in/upload/uploadfiles/files/housing_in_india_compendium_english_version2.pdf":
        "pmay-urban.gov.in/material/component4/housing_in_india_compendium_english_version2.pdf",
    "vikalpsangam.org/article/hunnarshala-builds-homes-and-entrepreneurs":
        "knowledge.wharton.upenn.edu/article/in-a-quakes-wake-hunnarshala-builds-homes-and-entrepreneurs",
    "wider.unu.edu/node/20553": "www3.wider.unu.edu/sites/default/files/wp2016-55.pdf",
}


# ---------------------------------------------------------------- sources
class SourceBook:
    """Deduplicates sources by URL across lenses and datasets."""

    def __init__(self):
        self.by_url = {}
        self.entries = []

    def add(self, group, title, publisher, date, url, verify):
        key = norm_url(url) or ("nourl:" + group + ":" + title)
        key = SAME_DOC.get(key, key)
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
            if "compiled" in v:
                e["verify"] = "compiled"
            elif any(x in ("fetched", "official", "notes") for x in v):
                e["verify"] = "fetched"
            elif v:
                e["verify"] = "snippet"
            else:
                e["verify"] = "NF"
        return self.entries



def sync_network_facts(lenses, inst):
    """Recompute the institution map counts in the institutions lens from the merged network."""
    lens = lenses.get("institutions")
    if not lens:
        return
    nodes, edges = inst["nodes"], inst["edges"]
    order = ["constitutional", "union", "state", "local", "market", "civil-society"]
    lv = {}
    for n in nodes:
        lv[n.get("level")] = lv.get(n.get("level"), 0) + 1
    levels = [x for x in order if x in lv] + sorted(x for x in lv if x not in order)
    rel = {}
    for e in edges:
        rel[e.get("relationship")] = rel.get(e.get("relationship"), 0) + 1
    top = sorted(rel.items(), key=lambda kv: (-kv[1], kv[0]))[:8]
    for st in lens.get("headline_stats", []):
        if st.get("id") == "institutions-s4":
            st["value"] = str(lv.get("union", 0))
            st["unit"] = "of %d nodes" % len(nodes)
            st["note"] = "%d mapped relationships across constitutional, union, state, local, market and civil-society levels. Counted at build time." % len(edges)
    for ch in lens.get("charts", []):
        if ch.get("id") == "institutions-c1":
            ch["series"][0]["points"] = [{"x": x, "y": lv[x]} for x in levels]
        elif ch.get("id") == "institutions-c2":
            ch["series"][0]["points"] = [{"x": k, "y": v} for k, v in top]
            ch["note"] = "Top 8 of %d edges. Counted at build time." % len(edges)


ACTOR_CSV_COLS = ["id", "name", "acronym", "type_group", "type", "sub_sectors", "roles", "hq_city",
                  "hq_state", "states_of_operation", "founding_year", "what_they_do", "scale_metric",
                  "rainmatter_partner", "website", "source_url", "source_url_2", "verification",
                  "group", "status", "aliases"]


def write_actors_csv(actors):
    """Rewrite data/actors.csv from actors.json so the published CSV never goes stale."""
    def cell(v):
        if isinstance(v, list):
            return "; ".join(str(x) for x in v)
        return "" if v is None else str(v)
    with open(os.path.join(DATA, "actors.csv"), "w", encoding="utf-8", newline="") as fh:
        w = csv.writer(fh, lineterminator="\n")
        w.writerow(ACTOR_CSV_COLS)
        for x in actors:
            w.writerow([cell(x.get(k)) for k in ACTOR_CSV_COLS])


URL_CELL = re.compile(r"^\s*https?://\S+(\s*;\s*https?://\S+)*\s*$")


def link_source_cells(t, key, book):
    """Turn bare URLs in a table's Source column into source chips (marker '@src:S1 S2')."""
    cols = [str(c).strip().lower() for c in t.get("columns") or []]
    idx = [i for i, c in enumerate(cols) if c in ("source", "sources")]
    if not idx:
        return
    used = []
    for r in t.get("rows") or []:
        for i in idx:
            if i >= len(r) or not isinstance(r[i], str) or not URL_CELL.match(r[i]):
                continue
            urls = [u.strip() for u in r[i].split(";") if u.strip()]
            ids = []
            for u in urls:
                e = book.by_url.get(norm_url(u))
                if not e:
                    host = re.sub(r"^https?://(www\.)?", "", u).split("/")[0]
                    body = r[cols.index("body")] if "body" in cols and len(urls) == 1 else ""
                    title = (str(body) + " (official site)") if body else "Page on " + host
                    ids.append(book.add(key, title, host, "NF", u, "snippet"))
                else:
                    if key not in e["groups"]:
                        e["groups"].append(key)
                    ids.append(e["id"])
            r[i] = "@src:" + " ".join(ids)
            used.extend(x for x in ids if x not in used)
    t["cell_src"] = used

# ---------------------------------------------------------------- facts
def validate_lens(d, path):
    ok = True
    for k in REQUIRED_LENS_KEYS:
        if k not in d:
            warn("%s: missing key '%s' (rendered as empty)" % (os.path.basename(path), k))
            d[k] = [] if k not in ("lens", "title") else os.path.splitext(os.path.basename(path))[0]
            ok = False
    return ok


# Build-time display names for chart categories, series names, units and
# state indicator labels. Short plain words; numbers are never touched.
SHORT = [
    (r"\bPMAY-G\b", "PMAY rural"), (r"\bPMAY-U\b", "PMAY urban"),
    (r"\(MoRD\)", "(Rural Development ministry)"), (r"\(MoHUA\)", "(Housing ministry)"),
    (r"\(MNRE\)", "(Renewable Energy ministry)"), (r"\bMoHFW\b", "Health ministry"),
    (r"\bMoSPI\b", "Statistics ministry"), (r"\bAHFC share\b", "Affordable housing finance company share"),
    (r"\bHFCs\b", "Housing finance companies"), (r"\bPSBs\b", "Public sector banks"),
    (r"\bRRBs\b", "Regional rural banks"), (r"\bSFBs\b", "small finance banks"),
    (r"\bAUM\b", "loans outstanding"), (r"\bBE\b", "budget estimate"), (r"(?<=FY\d\d )RE\b", "revised estimate"),
    (r"(?<=\d\d )RE\b", "revised estimate"),
    (r"\b(1[56]th) FC\b", r"\1 Finance Commission"), (r"\bULBs\b", "cities"), (r"\bULB\b", "city"),
    (r"\bRWH\b", "rainwater harvesting"), (r"\bRoom AC\b", "Room air conditioner"),
    (r"% with FHTC", "% with a household tap"), (r"\bAWCs\b", "Anganwadi centres"),
    (r"\bSUH\b", "homeless shelters"), (r"\bCIRPs\b", "insolvency cases"),
    (r"\bSBM-(?:Urban|U)\b", "Urban sanitation mission"), (r"\bSBM-G\b", "Rural sanitation mission"),
    (r"\bDDWS\b", "Drinking water department"), (r"\bTG-12\b", "2012 official estimate"),
    (r"\bPACs\b", "certificates"), (r"\bMtCO2e\b", "million tonnes CO2e"), (r"\bMLD\b", "million litres a day"),
    (r"\bMTPA\b", "million tonnes a year"), (r"(?<![\w/])MT\b", "million tonnes"),
    (r"\bNDRF\+NDMF\b", "National disaster funds"), (r"\bSDRF\+SDMF\b", "State disaster funds"),
    (r"\bCSR spend\b", "Company CSR spend"), (r"\bNCRB ADSI\b", "NCRB accidental deaths report"),
    (r"\bNCDC/IDSP\b", "Disease control centre"), (r"\bAMRUT\b", "AMRUT urban mission"),
    (r"\bJJM\b", "Rural tap water mission"), (r"\bEPR\b", "producer responsibility"),
]
SHORT_RX = [(re.compile(a), b) for a, b in SHORT]
SCOPE_RX = re.compile(r"MRTS|\bMetro\b", re.I)


def short_plain(t):
    if not isinstance(t, str):
        return t
    for rx, rep in SHORT_RX:
        t = rx.sub(rep, t)
    return re.sub(r"\b(\w+) \1\b", r"\1", t)


def clean_chart(c, lens):
    if c.get("type") not in CHART_TYPES:
        warn("%s %s: unknown chart type %r, drawn as bar" % (lens, c.get("id"), c.get("type")))
        c["type"] = "bar"
    good = []
    dropped = False
    c["unit"] = short_plain(c.get("unit"))
    c["x_label"] = short_plain(c.get("x_label"))
    for s in c.get("series") or []:
        pts = []
        for p in s.get("points") or []:
            if SCOPE_RX.search(str(p.get("x"))):
                dropped = True  # transport and mobility are out of scope
                continue
            y = p.get("y")
            if isinstance(y, str):
                try:
                    y = float(y.replace(",", ""))
                except ValueError:
                    warn("%s %s: non-numeric y %r dropped" % (lens, c.get("id"), p.get("y")))
                    continue
            if y is None:
                continue
            pts.append({"x": short_plain(str(p.get("x"))), "y": y})
        if pts:
            good.append({"name": short_plain(str(s.get("name", ""))), "points": pts})
    c["series"] = good
    if dropped:
        c["note"] = ((c.get("note") or "") + " Transport lines excluded by scope.").strip()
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
            s["unit"] = short_plain(s.get("unit"))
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
            link_source_cells(t, key, book)
            ncol = len(t.get("columns") or [])
            for r in t.get("rows") or []:
                if len(r) != ncol:
                    warn("%s %s: row length %d != %d columns" % (key, t.get("id"), len(r), ncol))
        for cf in d["conflicts"]:
            remap(cf, cf.get("topic"))
        d["flows"] = [f for f in d.get("flows") or [] if not SCOPE_RX.search(str(f.get("to", "")))]
        for f in d["flows"]:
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
    sys.path.insert(0, os.path.join(ROOT, "tools"))
    from plain_language import plain
    ds = {}
    # state indicators: one source entry per indicator URL
    rows, meta, numeric, categorical = read_states()
    ind = {}
    for c in numeric + categorical:
        m = meta["indicators"].get(c, {})
        vtag = "fetched" if "fetched" in (m.get("tag") or "") else "snippet"
        urls = [u.strip() for u in (m.get("url") or "").split(" ; ")] or [""]
        sids = []
        for n, u in enumerate(urls):
            title = m.get("source", c) + (" (part %d of %d)" % (n + 1, len(urls)) if len(urls) > 1 else "")
            sids.append(book.add("datasets", title, "State indicators", m.get("year"), u, vtag))
        ind[c] = {"label": short_plain(plain(m.get("label", c))), "unit": m.get("unit", ""), "year": m.get("year") or "NF",
                  "note": m.get("notes", ""), "src": sids, "kind": "num" if c in numeric else "cat"}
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
                "label": "Company CSR spend: %s (%s)" % (sec, "FY" + latest if mode == "latest" else "cumulative FY2014-15 to FY" + latest),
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
                            am.get("as_of"), "data/actors.json", "compiled")
    keep = ["id", "name", "acronym", "type_group", "type", "sub_sectors", "roles", "hq_city",
            "hq_state", "states_of_operation", "what_they_do", "scale_metric",
            "rainmatter_partner", "website", "source_url", "verification", "status"]
    write_actors_csv(a["actors"])
    ds["actors"] = {"rows": [{k: x.get(k) for k in keep} for x in a["actors"]],
                    "src": [ds_actor_sid], "method": am.get("method", ""),
                    "rule": am.get("states_of_operation_rule", "")}

    # institutions + definitions
    inst = load(os.path.join(DATA, "institutions.json"))
    # State-level additions (optional file): append nodes and edges, keep ids unique.
    add_path = os.path.join(DATA, "institutions_state_additions.json")
    if os.path.exists(add_path):
        add = load(add_path)
        ids = {n["id"] for n in inst["nodes"]}
        for n in add.get("nodes") or []:
            if n.get("id") in ids:
                warn("institutions additions: node id %s already used, skipped" % n.get("id"))
                continue
            ids.add(n["id"])
            inst["nodes"].append(n)
        # One edge per (source, target) pair, whatever its label.
        seen = {(e.get("source"), e.get("target")) for e in inst["edges"]}
        for e in add.get("edges") or []:
            k = (e.get("source"), e.get("target"))
            if e.get("source") not in ids or e.get("target") not in ids:
                warn("institutions additions: edge %s to %s has an unknown node, skipped" % k)
            elif k in seen:
                warn("institutions additions: edge %s to %s already mapped, skipped" % k)
            else:
                seen.add(k)
                inst["edges"].append(e)
        # State bodies with no sourced link stay in the departments table only.
        linked = {e.get("source") for e in inst["edges"]} | {e.get("target") for e in inst["edges"]}
        add_ids = {n.get("id") for n in add.get("nodes") or []}
        before = len(inst["nodes"])
        inst["nodes"] = [n for n in inst["nodes"] if n["id"] not in add_ids or n["id"] in linked]
        if before != len(inst["nodes"]):
            print("institutions additions: %d unlinked state bodies kept out of the network" % (before - len(inst["nodes"])))
    ds["institutions"] = {"nodes": inst["nodes"], "edges": inst["edges"],
                          "src": [book.add("datasets", inst["meta"]["title"], "Compiled register",
                                           inst["meta"].get("as_of"), "data/institutions.json", "compiled")]}
    df = load(os.path.join(DATA, "definitions.json"))
    ds["definitions"] = {"rows": df["definitions"],
                         "src": [book.add("datasets", df["meta"]["title"], "Compiled register",
                                          df["meta"].get("as_of"), "data/definitions.json", "compiled")]}

    # codes register
    cs = load(os.path.join(DATA, "codes_standards.json"))
    ds["codes"] = {"rows": cs["items"], "not_found": cs.get("not_found", []),
                   "src": [book.add("datasets", cs["meta"]["title"], "Compiled register",
                                    cs["meta"].get("compiled"), "data/codes_standards.json", "compiled")]}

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
                                          cr.get("as_of"), "data/commitments.json", "compiled")]}

    # schemes register (trimmed fields)
    sc = load(os.path.join(DATA, "schemes_built_env.json"))
    sm = sc["meta"]
    sch_sid = book.add("datasets", "The Schemes Register, release schemes-register-2026.12",
                       "urbanmorph/schemes", "2026-12-04", sm.get("source_url"), "fetched")
    skeep = ["name", "level", "state", "ministry_or_department", "primary_category",
             "categories", "budget_2026_27_cr", "url"]
    # transport and mobility are out of scope (user instruction): drop metro/rail rows
    transport = re.compile(r"\b(MRTS|metro|rapid transit|rail)\b", re.I)
    kept = [x for x in sc["schemes"] if not transport.search(x.get("name") or "")]
    if len(kept) < len(sc["schemes"]):
        warn("schemes register: %d transport rows dropped by scope" % (len(sc["schemes"]) - len(kept)))
    ds["schemes"] = {"rows": [{k: x.get(k) for k in skeep} for x in kept],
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


def _actor_key(name):
    """Lower case, no brackets, no company suffixes, single spaces."""
    k = re.sub(r"\s*\(.*?\)\s*", " ", str(name)).lower().replace("&", " and ")
    k = re.sub(r"[.,]", " ", k)
    k = re.sub(r"\b(limited|ltd|private|pvt|the)\b", " ", k)
    return re.sub(r"\s+", " ", k).strip()


def match_actors(lenses, actors):
    names, clash = {}, set()

    def put(key, name):
        if not key:
            return
        if key in names and names[key] != name:
            clash.add(key)
        else:
            names[key] = name

    for x in actors:
        put(x["name"].lower(), x["name"])
        put(_actor_key(x["name"]), x["name"])
        ac = (x.get("acronym") or "").strip()
        if ac and ac != "NF":
            put(ac.lower(), x["name"])
        for al in x.get("aliases") or []:
            put(al.lower(), x["name"])
            put(_actor_key(al), x["name"])
    for k in clash:
        warn("actor name or acronym '%s' fits more than one organisation, not linked" % k)
        names.pop(k, None)
    keys = sorted(names)

    def find(m):
        hit = names.get(str(m).lower().strip()) or names.get(_actor_key(m))
        if hit:
            return hit
        # A mention that starts one organisation's name, and only one, links to it.
        k = _actor_key(m)
        if len(k) < 4:
            return None
        cands = {names[n] for n in keys if n.startswith(k + " ")}
        return cands.pop() if len(cands) == 1 else None

    linked = total = 0
    for d in lenses.values():
        out = []
        for m in d.get("actors_mentioned") or []:
            hit = find(m)
            total += 1
            linked += bool(hit)
            out.append({"name": str(m), "actor": hit})
        d["actors_mentioned"] = out
    print("actor mentions linked: %d of %d" % (linked, total))


# ---------------------------------------------------------------- nav
def build_nav(lenses):
    nav = []
    placed = []
    for key, label, special, chapters in TABS:
        tab = {"key": key, "label": label, "blurb": TAB_BLURBS.get(key, ""),
               "special": SPECIAL[special] if special else None, "chapters": []}
        for title, items in chapters:
            secs = []
            for it in items:
                if it in lenses:
                    secs.append(it)
                    placed.append(it)
                else:
                    warn("tab %s: lens %s not found in facts/, skipped" % (key, it))
            if secs:
                tab["chapters"].append({"title": title, "sections": secs})
        nav.append(tab)
    extra = [k for k in sorted(lenses) if k not in placed]
    if extra:
        warn("lenses not placed in a tab, shown under More: %s" % ", ".join(extra))
        nav.insert(len(nav) - 1, {"key": "more", "label": "More", "blurb": "", "special": None,
                                  "chapters": [{"title": "More", "sections": extra}]})
        placed += extra
    return nav, placed


def collect_ids(obj, acc):
    """Collect every source id referenced anywhere in the model."""
    if isinstance(obj, dict):
        for k, v in obj.items():
            if k in ("source_ids", "src", "interest_disclosure_source_ids", "cell_src") and isinstance(v, list):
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
    sync_network_facts(lenses, datasets["institutions"])
    match_actors(lenses, datasets["actors"]["rows"])
    women_total, women_tabs = tag_women(lenses) if WOMEN_MARKER else (0, 0)
    sources = book.finish()
    nav, placed = build_nav(lenses)
    for k in lenses:
        if k not in QUESTIONS:
            warn("lens %s has no question, title used" % k)
        if k not in ANSWERS:
            warn("lens %s has no plain answer, first takeaway used" % k)
    sections = {}
    for k, d in lenses.items():
        ids = {c.get("id") for c in d["charts"]}
        key_charts = [c for c in KEY_CHARTS.get(k, []) if c in ids]
        for c in KEY_CHARTS.get(k, []):
            if c not in ids:
                warn("key chart %s not found, skipped" % c)
        if not key_charts:
            key_charts = [c.get("id") for c in d["charts"][:2]]
        sections[k] = {"q": QUESTIONS.get(k, d["title"]),
                       "a": ANSWERS.get(k, (d["takeaways"] or [""])[0]),
                       "stats": [s_["id"] for s_ in d["headline_stats"][:KEY_STATS]],
                       "charts": key_charts[:1]}

    stat_index = {s["id"]: (k, s) for k, d in lenses.items() for s in d["headline_stats"]}

    for sid, over in DISPLAY.items():
        if sid in stat_index:
            stat_index[sid][1].update(over)
        else:
            warn("display override %s: stat not found" % sid)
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
        "order": placed,
        "nav": nav,
        "sections": sections,
        "redirects": REDIRECTS,
        "sources": sources,
        "datasets": datasets,
        "glossary": GLOSSARY,
        "start": start,
        "disclosure": disclosure,
        "women": {"items": women_total, "tabs": women_tabs} if WOMEN_MARKER else None,
        "geo": project_geo(),
    }

    # chip check: every referenced id must exist in the Sources tab
    ids = set()
    collect_ids(model, ids)
    unused = [s["id"] for s in sources if s["id"] not in ids]
    if unused:
        warn("%d sources cited nowhere on the page were left out of the Sources tab" % len(unused))
        sources[:] = [s for s in sources if s["id"] in ids]
    known = {s["id"] for s in sources}
    missing = sorted(ids - known)
    assert not missing, "source chips without a Sources entry: %s" % missing

    # tab check: one row of tabs; every lens is a section in exactly one tab
    tab_keys = [t["key"] for t in nav]
    n_special = sum(1 for t in nav if t["special"])
    assert len(tab_keys) == len(set(tab_keys)), "duplicate tab keys"
    assert len(tab_keys) == len(TABS) + (1 if "more" in tab_keys else 0), (
        "tabs %d != %d" % (len(tab_keys), len(TABS)))
    assert n_special == len(SPECIAL), "a special view is missing from the tabs"
    assert sorted(placed) == sorted(lenses), "a lens is missing from the tabs or placed twice"
    # Tab keys win over lens keys in the hash (#money is the tab); sections use #q-<lens>.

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
    print("lenses: %d  tabs: %d (%d special)  sections: %d" % (len(lenses), len(tab_keys), n_special, len(placed)))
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
