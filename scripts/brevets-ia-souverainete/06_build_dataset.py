"""
06_build_dataset.py
Moteur deterministe de consolidation d'entites, d'agregation multi-sources et de production
des jeux de donnees de l'Observatoire « Souverainete IA : qui depose vraiment les brevets
d'intelligence artificielle en France et en Europe (2015-2026) ? ».

Sources croisees (100 % publiques, verifiees) :
  1. travail/epo_apps_enriched.jsonl (59 826 demandes EP OEB 2015-2026, dont 57 767 IA hors quantique)
  2. travail/mesr_inpi_ai_families.json + travail/sirene_cache.json (INPI/MESR-PATSTAT + SIRENE)
  3. travail/oecd_patents.json (OCDE STI IP5 & PCT IA 2015-2024)
  4. travail/epo_dashboard_2025.json (EPO Technology Dashboard 2025, denominateurs tous domaines)

Sorties :
  - sortie/donnees.json (toutes les series, matrices, bilans souverainete, classements)
  - sortie/deposants.json (index filtrable des 250 principaux deposants consolides France + Europe + Monde)
  - sortie/consolidation_log.json (audit avant/apres de chaque entite consolidee)
"""
import json
import re
import unicodedata
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(r"C:\Dev\_donnees\brevets-ia-souverainete")
TRAV = ROOT / "travail"
SORTIE = ROOT / "sortie"
SORTIE.mkdir(exist_ok=True)

EU27 = {
    "AT", "BE", "BG", "HR", "CY", "CZ", "DK", "EE", "FI", "FR", "DE", "GR",
    "HU", "IE", "IT", "LV", "LT", "LU", "MT", "NL", "PL", "PT", "RO", "SK",
    "SI", "ES", "SE"
}
EUROPE_EPO = EU27 | {"GB", "CH", "NO", "IS", "LI", "TR", "RS", "MC", "SM", "AL", "MK", "ME"}

COUNTRY_NAMES = {
    "US": "États-Unis", "CN": "Chine", "JP": "Japon", "DE": "Allemagne",
    "KR": "Corée du Sud", "FR": "France", "GB": "Royaume-Uni", "NL": "Pays-Bas",
    "SE": "Suède", "CH": "Suisse", "IN": "Inde", "IL": "Israël", "CA": "Canada",
    "FI": "Finlande", "IE": "Irlande", "IT": "Italie", "TW": "Taïwan",
    "AU": "Australie", "KY": "Îles Caïmans", "SG": "Singapour", "BE": "Belgique",
    "ES": "Espagne", "AT": "Autriche", "DK": "Danemark", "BB": "Barbade",
    "NO": "Norvège", "PL": "Pologne", "LU": "Luxembourg", "CZ": "Tchéquie",
    "PT": "Portugal", "HU": "Hongrie", "RO": "Roumanie", "GR": "Grèce",
    "EU27": "Union européenne (UE-27)",
}

REGION_NAMES_INSEE = {
    "11": "Île-de-France", "24": "Centre-Val de Loire", "27": "Bourgogne-Franche-Comté",
    "28": "Normandie", "32": "Hauts-de-France", "44": "Grand Est",
    "52": "Pays de la Loire", "53": "Bretagne", "75": "Nouvelle-Aquitaine",
    "76": "Occitanie", "84": "Auvergne-Rhône-Alpes", "93": "Provence-Alpes-Côte d'Azur",
    "94": "Corse", "01": "Guadeloupe", "02": "Martinique", "03": "Guyane",
    "04": "La Réunion", "06": "Mayotte",
}

def norm_key(s):
    s = re.sub(r"\s+", " ", (s or "").replace("\n", " ")).strip()
    s_nfd = unicodedata.normalize("NFD", s)
    s_ascii = "".join(ch for ch in s_nfd if unicodedata.category(ch) != "Mn")
    s_low = s_ascii.lower()
    s_low = re.sub(r"[^a-z0-9 ]+", " ", s_low)
    return re.sub(r"\s+", " ", s_low).strip()

# ==============================================================================
# CONSOLIDATION FORENSIQUE D'ENTITES (fondee sur l'audit exhaustif des noms bruts)
# Chaque regle : (canon_id, nom_affiche, pays_siege, categorie, controle, note, regex_list)
# categorie: 'industriel' | 'public' | 'startup_pme' | 'bigtech_hors_ue'
# controle: 'fr_souverain' | 'fr_filiale_etrangere' | 'fr_rachetee' | 'fr_flip_us' | 'ue' | 'hors_ue'
# ==============================================================================
RULES = [
    # --- FRANCE : RECHERCHE PUBLIQUE & UNIVERSITES ---
    ("cea", "CEA (Commissariat à l'énergie atomique)", "FR", "public", "fr_souverain",
     "1er organisme public européen en brevets IA à l'OEB (CEA-Leti, CEA-List).",
     [r"\bcommissariat a l energie atomique\b", r"^cea$"]),
    ("cnrs", "CNRS (Centre national de la recherche scientifique)", "FR", "public", "fr_souverain",
     "Premier opérateur de recherche fondamentale, fortement co-déposant avec les universités et industriels.",
     [r"\bcentre national de la recherche scientifique\b", r"^cnrs\b", r"\bcnrs$"]),
    ("inria", "INRIA (Institut national de recherche en numérique)", "FR", "public", "fr_souverain",
     "Institut national dédié aux sciences du numérique, fort en machine learning, vision et valorisation startups.",
     [r"\binstitut national de recherche en informatique et en automatique\b", r"\binria\b"]),
    ("inserm", "Inserm (Recherche médicale)", "FR", "public", "fr_souverain",
     "Recherche biomédicale publique, IA appliquée à l'imagerie clinique et aux biomarqueurs.",
     [r"\binstitut national de la sante et de la recherche medicale\b", r"\binserm\b"]),
    ("univ_paris_saclay", "Université Paris-Saclay", "FR", "public", "fr_souverain",
     "Pôle universitaire majeur du plateau de Saclay.",
     [r"\buniversite paris saclay\b"]),
    ("sorbonne_univ", "Sorbonne Université", "FR", "public", "fr_souverain",
     "Université de recherche parisienne, forte en imagerie médicale, robotique et apprentissage.",
     [r"\bsorbonne universite\b", r"\buniversite pierre et marie curie\b"]),
    ("univ_grenoble", "Université Grenoble Alpes", "FR", "public", "fr_souverain",
     "Écosystème grenoblois en synergie directe avec le CEA-Leti et l'INRIA.",
     [r"\buniversite grenoble alpes\b", r"\buniversite joseph fourier\b"]),
    ("imt", "Institut Mines-Télécom (IMT)", "FR", "public", "fr_souverain",
     "Réseau d'écoles d'ingénieurs télécoms et numérique.",
     [r"\binstitut mines telecom\b"]),
    ("ifpen", "IFP Energies nouvelles", "FR", "public", "fr_souverain",
     "Organisme public de recherche énergie, mobilité et géosciences IA.",
     [r"\bifp energies nouvelles\b"]),
    ("polytechnique", "École Polytechnique", "FR", "public", "fr_souverain",
     "Grande école d'ingénieurs (Institut Polytechnique de Paris).",
     [r"^ecole polytechnique$"]),
    ("grenoble_inp", "Grenoble INP (Institut polytechnique de Grenoble)", "FR", "public", "fr_souverain",
     "Établissement public d'ingénierie de Grenoble.",
     [r"\binstitut polytechnique de grenoble\b", r"\bgrenoble inp\b"]),
    ("bcom", "IRT b<>com (Fondation B-COM)", "FR", "public", "fr_souverain",
     "Institut de recherche technologique numérique basé à Rennes.",
     [r"\bfondation b com\b", r"\birt b com\b"]),
    ("onera", "ONERA (Recherche aérospatiale)", "FR", "public", "fr_souverain",
     "Centre français de recherche aérospatiale (radar, vision, systèmes autonomes).",
     [r"\boffice national d etudes et de recherches aerospatiales\b", r"\bonera\b"]),
    ("univ_toulouse3", "Université Toulouse III - Paul Sabatier", "FR", "public", "fr_souverain",
     "Pôle toulousain (ANITI, aéronautique, santé).",
     [r"\buniversite toulouse iii\b", r"\bpaul sabatier\b"]),
    ("univ_lille", "Université de Lille", "FR", "public", "fr_souverain", "", [r"\buniversite de lille\b"]),
    ("univ_montpellier", "Université de Montpellier", "FR", "public", "fr_souverain", "", [r"\buniversite de montpellier\b"]),
    ("centralesupelec", "CentraleSupélec", "FR", "public", "fr_souverain", "", [r"\bcentralesupelec\b"]),
    ("univ_bordeaux", "Université de Bordeaux", "FR", "public", "fr_souverain", "", [r"\buniversite de bordeaux\b"]),
    ("univ_lorraine", "Université de Lorraine", "FR", "public", "fr_souverain", "", [r"\buniversite de lorraine\b"]),
    ("univ_aix_marseille", "Aix-Marseille Université", "FR", "public", "fr_souverain", "", [r"\buniversite d aix marseille\b", r"\baix marseille universite\b"]),
    ("ap_hp", "AP-HP (Assistance Publique - Hôpitaux de Paris)", "FR", "public", "fr_souverain", "",
     [r"\bassistance publique hopitaux de paris\b"]),

    # --- FRANCE : GRANDS INDUSTRIELS & GROUPES ---
    ("thales", "Thales (incl. Thales DIS / Gemalto)", "FR", "industriel", "fr_souverain",
     "Défense, aérospatial, cybersécurité et identité numérique (intègre Gemalto / Thales DIS).",
     [r"^thales\b", r"\bgemalto\b"]),
    ("idemia", "Idemia (incl. ex-Morpho / Safran I&S)", "FR", "industriel", "fr_souverain",
     "Leader mondial de la biométrie et de la vision IA (consolide Idemia, Morpho et ex-Safran Identity & Security).",
     [r"\bidemia\b", r"^morpho$", r"\bsafran identity security\b"]),
    ("interdigital_fr", "InterDigital France (ex-Thomson Licensing)", "FR", "industriel", "fr_filiale_etrangere",
     "Portefeuille déposé depuis la France par les filiales d'InterDigital (USA) après le rachat de la division brevets de Technicolor/Thomson Licensing en 2018.",
     [r"\bthomson licensing\b", r"\binterdigital ce patent holdings\b", r"\binterdigital vc holdings france\b"]),
    ("slb_fr", "Schlumberger (Services Pétroliers SLB France)", "FR", "industriel", "fr_filiale_etrangere",
     "Entité R&D domiciliée en France du groupe multinational SLB (ex-Schlumberger, siège opérationnel USA/Curaçao) : IA géophysique et sous-sol.",
     [r"\bservices petroliers schlumberger\b", r"\bschlumberger\b"]),
    ("dassault_systemes", "Dassault Systèmes", "FR", "industriel", "fr_souverain",
     "Jumeaux numériques industriels, CAO 3D et simulation augmentée par IA.",
     [r"\bdassault systemes\b"]),
    ("valeo", "Valeo (incl. Comfort, Vision & filiales)", "FR", "industriel", "fr_souverain",
     "Équipementier automobile ADAS / vision IA (inclut filiale allemande Valeo Schalter und Sensoren GmbH).",
     [r"\bvaleo\b"]),
    ("orange", "Orange", "FR", "industriel", "fr_souverain",
     "Réseaux autonomes, NLP, vision et télécoms IA.",
     [r"^orange$", r"^orange sa$"]),
    ("renault", "Renault Group (incl. Ampere)", "FR", "industriel", "fr_souverain",
     "Véhicule défini par logiciel, ADAS et vision embarquée (inclut Ampere SAS).",
     [r"^renault\b", r"\bampere sas\b"]),
    ("atos_bull", "Atos / Bull", "FR", "industriel", "fr_souverain",
     "Calcul haute performance (HPC), sécurité et serveurs IA (Bull SAS + Atos France).",
     [r"^bull sas$", r"^atos france\b", r"^atos\b"]),
    ("amadeus", "Amadeus", "FR", "industriel", "fr_souverain",
     "Centre R&D de Sophia-Antipolis : tarification prédictive, optimisation et NLP voyage.",
     [r"\bamadeus s a s\b", r"^amadeus$"]),
    ("stellantis_fr", "Stellantis / PSA France", "FR", "industriel", "fr_souverain",
     "Périmètre français (PSA Automobiles SA + Stellantis Auto SAS) : aide à la conduite et vision.",
     [r"\bpsa automobiles\b", r"\bstellantis auto\b", r"\bpeugeot citroen automobiles\b"]),
    ("loreal", "L'Oréal", "FR", "industriel", "fr_souverain",
     "Diagnostic peau/cheveux par vision par ordinateur et formulation assistée par IA.",
     [r"^l oreal\b"]),
    ("safran", "Safran (hors ex-Morpho)", "FR", "industriel", "fr_souverain",
     "Aéronautique, défense, maintenance prédictive et vision embarquée.",
     [r"^safran$", r"^safran electronics\b", r"^safran aircraft\b", r"^safran helicopter\b", r"^safran landing\b", r"^safran tech\b"]),
    ("airbus", "Airbus", "FR", "industriel", "fr_souverain",
     "Aéronautique, défense, spatial et hélicoptères autonomes.",
     [r"^airbus\b"]),
    ("stmicro", "STMicroelectronics", "FR", "industriel", "fr_souverain",
     "Semi-conducteurs embarqués et IA en périphérie (Edge AI ; inclut Rousset SAS et holding IP suisse International N.V.).",
     [r"\bstmicroelectronics\b"]),
    ("totalenergies", "TotalEnergies OneTech", "FR", "industriel", "fr_souverain",
     "Géosciences, énergie et maintenance prédictive IA.",
     [r"\btotalenergies\b", r"^total se$"]),
    ("sanofi", "Sanofi", "FR", "industriel", "fr_souverain",
     "Découverte de médicaments et essais cliniques assistés par IA.",
     [r"^sanofi\b"]),
    ("schneider", "Schneider Electric", "FR", "industriel", "fr_souverain",
     "Gestion énergétique industrielle et automatisation IA.",
     [r"\bschneider electric\b"]),
    ("essilor", "EssilorLuxottica (Essilor International)", "FR", "industriel", "fr_souverain",
     "Optique, vision et lunettes intelligentes.",
     [r"\bessilor international\b"]),
    ("biomerieux", "bioMérieux", "FR", "industriel", "fr_souverain",
     "Diagnostic in vitro et microbiologie par vision IA.",
     [r"\bbiomerieux\b"]),
    ("edf", "EDF (Électricité de France)", "FR", "industriel", "fr_souverain", "", [r"\belectricite de france\b", r"^edf$"]),
    ("sncf", "SNCF", "FR", "industriel", "fr_souverain", "", [r"\bsncf\b"]),
    ("alstom", "Alstom", "FR", "industriel", "fr_souverain", "", [r"\balstom\b"]),
    ("sagemcom", "Sagemcom", "FR", "industriel", "fr_souverain", "", [r"\bsagemcom\b"]),
    ("saint_gobain", "Saint-Gobain", "FR", "industriel", "fr_souverain", "", [r"\bsaint gobain\b"]),
    ("guerbet", "Guerbet", "FR", "industriel", "fr_souverain", "", [r"^guerbet\b"]),
    ("bic", "Société BIC", "FR", "industriel", "fr_souverain", "", [r"\bsociete bic\b"]),
    ("ovh", "OVHcloud", "FR", "industriel", "fr_souverain", "", [r"^ovh$", r"^ovh sas$"]),
    ("worldline", "Worldline", "FR", "industriel", "fr_souverain", "", [r"^worldline\b"]),
    ("alcatel_lucent", "Alcatel-Lucent (avant intégration Nokia)", "FR", "industriel", "fr_filiale_etrangere",
     "Dépôts historiques avant bascule de la propriété intellectuelle vers Nokia (Finlande).",
     [r"^alcatel lucent$"]),
    ("imra_europe", "IMRA Europe (groupe Aisin / Toyota)", "FR", "industriel", "fr_filiale_etrangere",
     "Centre R&D basé à Sophia-Antipolis détenu par le groupe japonais Aisin / Toyota.",
     [r"\bimra europe\b"]),
    ("solystic", "Solystic", "FR", "industriel", "fr_souverain", "", [r"^solystic\b"]),
    ("chanel", "Chanel", "FR", "industriel", "fr_souverain", "", [r"^chanel\b"]),
    ("suez", "Suez", "FR", "industriel", "fr_souverain", "", [r"^suez\b"]),
    ("imprimerie_nat", "IN Groupe (Imprimerie Nationale)", "FR", "industriel", "fr_souverain", "", [r"\bimprimerie nationale\b"]),
    ("framatome", "Framatome", "FR", "industriel", "fr_souverain", "", [r"^framatome\b"]),
    ("air_liquide", "Air Liquide", "FR", "industriel", "fr_souverain", "", [r"\bl air liquide\b", r"^air liquide\b"]),
    ("michelin", "Michelin", "FR", "industriel", "fr_souverain", "", [r"\bmichelin\b"]),
    ("arianegroup", "ArianeGroup", "FR", "industriel", "fr_souverain", "", [r"^arianegroup\b"]),

    # --- FRANCE : STARTUPS, SCALE-UPS & PME DEEPTECH IA ---
    ("myscript", "MyScript", "FR", "startup_pme", "fr_souverain",
     "PME/scale-up nantaise spécialisée en reconnaissance d'écriture manuscrite et NLP/IA.",
     [r"^myscript\b"]),
    ("grai_matter", "GrAI Matter Labs", "FR", "startup_pme", "fr_rachetee",
     "Pépite française de puces neuromorphiques IA (Paris), rachetée par l'américain Snap Inc. fin 2023.",
     [r"\bgrai matter labs\b", r"\bgral matter labs\b"]),
    ("dental_monitoring", "Dental Monitoring", "FR", "startup_pme", "fr_souverain",
     "Licorne française de suivi orthodontique par vision par ordinateur et IA.",
     [r"\bdental monitoring\b"]),
    ("isorg", "ISORG", "FR", "startup_pme", "fr_souverain",
     "Deeptech grenobloise issue du CEA-Liten : capteurs optiques et biométrie IA.",
     [r"^isorg\b"]),
    ("mipsology", "Mipsology", "FR", "startup_pme", "fr_rachetee",
     "Startup française d'accélération de réseaux de neurones sur FPGA (Palaiseau), rachetée par l'américain AMD en 2023.",
     [r"\bmipsology\b"]),
    ("another_brain", "AnotherBrain", "FR", "startup_pme", "fr_souverain",
     "Startup parisienne d'IA frugale et explicable bio-inspirée.",
     [r"\banother brain\b", r"\banotherbrain\b"]),
    ("pasqal", "Pasqal", "FR", "startup_pme", "fr_souverain",
     "Champion français du calcul quantique à atomes neutres (brevets hybrides IA/quantique inclus ici hors quantique pur).",
     [r"^pasqal\b"]),
    ("owkin", "Owkin (FR + holding Owkin, Inc. US)", "FR", "startup_pme", "fr_flip_us",
     "Licorne franco-américaine d'IA biomédicale : majorité de ses brevets EP déposée via sa maison-mère américaine Owkin, Inc.",
     [r"^owkin\b"]),
    ("prophesee", "Prophesee (incl. ex-Chronocam)", "FR", "startup_pme", "fr_souverain",
     "Deeptech parisienne de capteurs de vision neuromorphique événementielle.",
     [r"^prophesee\b", r"^chronocam\b"]),
    ("aldebaran", "Aldebaran Robotics", "FR", "startup_pme", "fr_rachetee",
     "Pionnier français de la robotique humanoïde IA, passé sous contrôle japonais (SoftBank) puis allemand (United Robotics).",
     [r"\baldebaran robotics\b"]),
    ("datakalab", "Datakalab", "FR", "startup_pme", "fr_souverain",
     "Startup parisienne de vision par ordinateur embarquée et d'analyse vidéo.",
     [r"^datakalab\b"]),
    ("fortia", "Fortia Financial Solutions", "FR", "startup_pme", "fr_souverain", "", [r"\bfortia financial\b"]),
    ("invoxia", "Invoxia", "FR", "startup_pme", "fr_souverain", "", [r"^invoxia\b"]),
    ("quantum_surgical", "Quantum Surgical", "FR", "startup_pme", "fr_souverain", "", [r"\bquantum surgical\b"]),
    ("aryballe", "Aryballe", "FR", "startup_pme", "fr_souverain", "", [r"^aryballe\b"]),
    ("ummon", "Ummon HealthTech", "FR", "startup_pme", "fr_souverain", "", [r"\bummon healthtech\b"]),
    ("caranx", "Caranx Medical", "FR", "startup_pme", "fr_souverain", "", [r"\bcaranx medical\b"]),
    ("zama", "Zama", "FR", "startup_pme", "fr_souverain",
     "Licorne française du chiffrement homomorphe appliqué à l'IA confidentielle.",
     [r"^zama sas$", r"^zama$"]),
    ("wandercraft", "Wandercraft", "FR", "startup_pme", "fr_souverain", "", [r"^wandercraft\b"]),
    ("snips", "Snips", "FR", "startup_pme", "fr_rachetee",
     "Startup française d'assistant vocal IA embarqué, rachetée par l'américain Sonos en 2019.",
     [r"^snips$"]),
    ("extrality", "Extrality", "FR", "startup_pme", "fr_souverain", "", [r"^extrality\b"]),
    ("lighton", "LightOn", "FR", "startup_pme", "fr_souverain", "", [r"^lighton\b"]),

    # --- EUROPE HORS FRANCE (ALLEMAGNE, PAYS-BAS, SUEDE, FINLANDE, SUISSE, UK) ---
    ("siemens", "Siemens (AG, Healthineers, Mobility)", "DE", "industriel", "ue",
     "1er déposant industriel européen en IA à l'OEB (automatisation, imagerie médicale Healthineers, mobilité).",
     [r"^siemens\b"]),
    ("bosch", "Robert Bosch", "DE", "industriel", "ue",
     "2e déposant allemand et industriel européen majeur (ADAS, industrie 4.0, capteurs IA).",
     [r"\brobert bosch\b"]),
    ("philips", "Koninklijke Philips", "NL", "industriel", "ue",
     "Leader néerlandais de l'IA médicale et de l'imagerie clinique.",
     [r"\bkoninklijke philips\b", r"^philips\b"]),
    ("ericsson", "Ericsson", "SE", "industriel", "ue",
     "Réseaux 5G/6G pilotés par IA et apprentissage par renforcement.",
     [r"\btelefonaktiebolaget lm ericsson\b", r"^ericsson\b"]),
    ("nokia", "Nokia (Technologies & Networks)", "FI", "industriel", "ue",
     "Télécoms et réseaux IA ; capte une large part des inventions issues de Bell Labs France (Saclay).",
     [r"^nokia\b"]),
    ("fraunhofer", "Fraunhofer-Gesellschaft", "DE", "public", "ue",
     "Principal réseau de recherche appliquée allemand (2e organisme public européen derrière le CEA).",
     [r"\bfraunhofer\b"]),
    ("sap", "SAP SE", "DE", "industriel", "ue",
     "Logiciels d'entreprise, NLP métier et agents ERP.",
     [r"^sap se$", r"^sap ag$"]),
    ("bmw", "BMW (Bayerische Motoren Werke)", "DE", "industriel", "ue", "", [r"\bbayerische motoren werke\b", r"^bmw\b"]),
    ("continental", "Continental (Automotive, Autonomous Mobility, Temic)", "DE", "industriel", "ue",
     "Équipementier automobile allemand (consolide Continental Automotive, Autonomous Mobility et Conti Temic).",
     [r"\bcontinental automotive\b", r"\bcontinental teves\b", r"\bcontinental autonomous mobility\b", r"\bconti temic\b"]),
    ("volkswagen", "Volkswagen", "DE", "industriel", "ue", "", [r"\bvolkswagen\b"]),
    ("audi", "Audi AG", "DE", "industriel", "ue", "", [r"^audi ag$"]),
    ("mercedes", "Mercedes-Benz / Daimler", "DE", "industriel", "ue", "", [r"\bmercedes benz\b", r"^daimler\b"]),
    ("deutsche_telekom", "Deutsche Telekom", "DE", "industriel", "ue", "", [r"\bdeutsche telekom\b"]),
    ("zeiss", "Carl Zeiss", "DE", "industriel", "ue", "", [r"\bcarl zeiss\b"]),
    ("basf", "BASF", "DE", "industriel", "ue", "", [r"^basf\b"]),
    ("bayer", "Bayer", "DE", "industriel", "ue", "", [r"^bayer aktiengesellschaft\b", r"^bayer ag$"]),
    ("zf_friedrichshafen", "ZF Friedrichshafen", "DE", "industriel", "ue", "", [r"\bzf friedrichshafen\b"]),
    ("infineon", "Infineon Technologies", "DE", "industriel", "ue", "", [r"\binfineon technologies\b"]),
    ("bundesdruckerei", "Bundesdruckerei", "DE", "industriel", "ue", "", [r"\bbundesdruckerei\b"]),
    ("max_planck", "Max-Planck-Gesellschaft", "DE", "public", "ue", "", [r"\bmax planck\b"]),
    ("fau_erlangen", "Université Friedrich-Alexander Erlangen-Nürnberg", "DE", "public", "ue", "", [r"\bfriedrich alexander universitat\b"]),
    ("helsing", "Helsing (IA de défense)", "DE", "startup_pme", "ue",
     "Licorne européenne de l'IA de défense (Munich / Paris / Londres).",
     [r"^helsing\b"]),
    ("aleph_alpha", "Aleph Alpha", "DE", "startup_pme", "ue", "", [r"\baleph alpha\b"]),
    ("imec", "IMEC (Recherche nanoélectronique, Belgique)", "BE", "public", "ue",
     "Centre de recherche européen en nanoélectronique et puces IA (Louvain, Belgique).",
     [r"^imec\b"]),
    ("asml", "ASML", "NL", "industriel", "ue",
     "Leader mondial néerlandais des machines de lithographie pour semi-conducteurs IA.",
     [r"^asml\b"]),
    ("nxp", "NXP Semiconductors", "NL", "industriel", "ue", "", [r"^nxp b v$", r"^nxp semiconductors\b"]),
    ("multiverse_computing", "Multiverse Computing", "ES", "startup_pme", "ue",
     "Scale-up espagnole d'IA quantique et de compression de modèles de langage (Saint-Sébastien).",
     [r"\bmultiverse computing\b"]),
    ("feedzai", "Feedzai", "PT", "startup_pme", "ue",
     "Licorne portugaise d'IA antifraude financière.",
     [r"^feedzai\b"]),
    ("abb", "ABB", "CH", "industriel", "hors_ue", "", [r"^abb schweiz\b", r"^abb research\b", r"^abb ab$"]),
    ("eth_zurich", "ETH Zurich", "CH", "public", "hors_ue", "", [r"\beth zurich\b", r"\beth zrich\b"]),
    ("epfl", "EPFL Lausanne", "CH", "public", "hors_ue", "", [r"\becole polytechnique federale de lausanne\b", r"\bepfl\b"]),
    ("bt", "British Telecom (BT)", "GB", "industriel", "hors_ue", "", [r"\bbritish telecommunications\b"]),
    ("imagination", "Imagination Technologies", "GB", "industriel", "hors_ue", "", [r"\bimagination technologies\b"]),
    ("here", "HERE Global", "NL", "industriel", "ue", "", [r"\bhere global\b"]),
    ("fingerprint_cards", "Fingerprint Cards", "SE", "industriel", "ue", "", [r"\bfingerprint cards\b"]),
    ("axis", "Axis Communications", "SE", "industriel", "ue", "", [r"^axis ab$"]),
    ("volvo_car", "Volvo Car Corporation", "SE", "industriel", "ue", "", [r"\bvolvo car\b"]),
    ("accenture", "Accenture Global Solutions (Irlande)", "IE", "bigtech_hors_ue", "hors_ue",
     "Holding IP irlandaise du groupe de conseil Accenture (capte notamment la R&D du centre de Sophia-Antipolis).",
     [r"\baccenture global\b"]),
    ("aptiv", "Aptiv Technologies (Barbade / conduite autonome)", "BB", "bigtech_hors_ue", "hors_ue",
     "Équipementier conduite autonome (ex-Delphi), propriété intellectuelle domiciliée à la Barbade.",
     [r"\baptiv technologies\b"]),

    # --- GEANTS MONDIAUX HORS EUROPE (USA, CHINE, COREE, JAPON, INDE, ISRAEL) ---
    ("samsung", "Samsung (Electronics, Display, SDS)", "KR", "bigtech_hors_ue", "hors_ue",
     "1er déposant mondial de brevets IA à l'OEB (vision, semi-conducteurs IA, terminaux).",
     [r"^samsung\b"]),
    ("alphabet", "Alphabet (Google, DeepMind, Waymo, X)", "US", "bigtech_hors_ue", "hors_ue",
     "Géant américain consolidant Google LLC/Inc., DeepMind (UK, 302 brevets), Waymo et X Development.",
     [r"^google\b", r"\bdeepmind technologies\b", r"^waymo\b", r"^x development\b"]),
    ("microsoft", "Microsoft", "US", "bigtech_hors_ue", "hors_ue",
     "Leader américain en NLP/LLM, ML système et agents logiciels.",
     [r"^microsoft\b"]),
    ("huawei", "Huawei (Technologies & Cloud)", "CN", "bigtech_hors_ue", "hors_ue",
     "1er déposant chinois en Europe (réseaux IA, vision, modèles fondationnels, cloud).",
     [r"^huawei\b"]),
    ("qualcomm", "Qualcomm", "US", "bigtech_hors_ue", "hors_ue", "", [r"^qualcomm\b"]),
    ("fujitsu", "Fujitsu", "JP", "bigtech_hors_ue", "hors_ue", "", [r"^fujitsu\b"]),
    ("sony", "Sony (Group, Interactive, Semiconductor)", "JP", "bigtech_hors_ue", "hors_ue", "", [r"^sony\b"]),
    ("baidu", "Baidu (Netcom, Online, Baidu USA)", "CN", "bigtech_hors_ue", "hors_ue", "", [r"\bbaidu\b"]),
    ("intel", "Intel", "US", "bigtech_hors_ue", "hors_ue", "", [r"^intel corporation\b", r"^intel ip\b"]),
    ("tencent", "Tencent (Shenzhen & America)", "CN", "bigtech_hors_ue", "hors_ue", "", [r"^tencent\b"]),
    ("tcs", "Tata Consultancy Services (TCS)", "IN", "bigtech_hors_ue", "hors_ue", "", [r"\btata consultancy services\b"]),
    ("lg", "LG (Electronics, Energy, AI Research)", "KR", "bigtech_hors_ue", "hors_ue", "", [r"^lg electronics\b", r"^lg energy\b", r"^lg display\b", r"^lg innotek\b"]),
    ("nec", "NEC Corporation", "JP", "bigtech_hors_ue", "hors_ue", "", [r"^nec corporation\b", r"^nec laboratories\b"]),
    ("apple", "Apple", "US", "bigtech_hors_ue", "hors_ue", "", [r"^apple inc\b"]),
    ("snap", "Snap Inc.", "US", "bigtech_hors_ue", "hors_ue", "", [r"^snap inc\b"]),
    ("meta", "Meta Platforms (incl. Facebook)", "US", "bigtech_hors_ue", "hors_ue", "", [r"^meta platforms\b", r"^facebook\b"]),
    ("oppo", "OPPO Mobile", "CN", "bigtech_hors_ue", "hors_ue", "", [r"\boppo mobile\b"]),
    ("panasonic", "Panasonic", "JP", "bigtech_hors_ue", "hors_ue", "", [r"^panasonic\b"]),
    ("toyota", "Toyota Motor", "JP", "bigtech_hors_ue", "hors_ue", "", [r"\btoyota jidosha\b", r"\btoyota motor\b", r"\btoyota research\b"]),
    ("honda", "Honda (Motor & Research Institute)", "JP", "bigtech_hors_ue", "hors_ue", "", [r"\bhonda motor\b", r"\bhonda research institute\b"]),
    ("canon", "Canon", "JP", "bigtech_hors_ue", "hors_ue", "", [r"^canon kabushiki\b", r"^canon inc\b"]),
    ("xiaomi", "Xiaomi", "CN", "bigtech_hors_ue", "hors_ue", "", [r"\bxiaomi\b"]),
    ("alibaba", "Alibaba (holdings Îles Caïmans & Chine)", "KY", "bigtech_hors_ue", "hors_ue",
     "Portefeuille IP européen déposé majoritairement via sa holding domiciliée aux Îles Caïmans (KY).",
     [r"\balibaba\b"]),
    ("bytedance", "ByteDance (incl. Beijing Zitiao)", "CN", "bigtech_hors_ue", "hors_ue", "", [r"\bbytedance\b", r"\bbeijing zitiao\b"]),
    ("mitsubishi", "Mitsubishi Electric", "JP", "bigtech_hors_ue", "hors_ue", "", [r"\bmitsubishi electric\b"]),
    ("ricoh", "Ricoh", "JP", "bigtech_hors_ue", "hors_ue", "", [r"^ricoh\b"]),
    ("fujifilm", "FUJIFILM", "JP", "bigtech_hors_ue", "hors_ue", "", [r"^fujifilm\b"]),
    ("hitachi", "Hitachi", "JP", "bigtech_hors_ue", "hors_ue", "", [r"^hitachi\b"]),
    ("ibm", "IBM", "US", "bigtech_hors_ue", "hors_ue", "", [r"\binternational business machines\b"]),
    ("ge", "General Electric / GE Healthcare", "US", "bigtech_hors_ue", "hors_ue", "", [r"^general electric\b", r"^ge precision healthcare\b", r"^ge healthcare\b"]),
    ("boeing", "Boeing", "US", "bigtech_hors_ue", "hors_ue", "", [r"\bboeing company\b"]),
    ("honeywell", "Honeywell", "US", "bigtech_hors_ue", "hors_ue", "", [r"^honeywell\b"]),
    ("intuit", "Intuit", "US", "bigtech_hors_ue", "hors_ue", "", [r"^intuit inc\b"]),
    ("magic_leap", "Magic Leap", "US", "bigtech_hors_ue", "hors_ue", "", [r"^magic leap\b"]),
    ("3m", "3M Innovative Properties", "US", "bigtech_hors_ue", "hors_ue", "", [r"^3m innovative\b"]),
    ("goodix", "Shenzhen Goodix Technology", "CN", "bigtech_hors_ue", "hors_ue", "", [r"\bshenzhen goodix\b"]),
    ("mobileye", "Mobileye Vision Technologies", "IL", "bigtech_hors_ue", "hors_ue", "", [r"\bmobileye\b"]),
    ("hp", "HP (Hewlett-Packard)", "US", "bigtech_hors_ue", "hors_ue", "", [r"\bhewlett packard\b"]),
    ("zte", "ZTE Corporation", "CN", "bigtech_hors_ue", "hors_ue", "", [r"^zte corporation\b"]),
    ("oracle", "Oracle", "US", "bigtech_hors_ue", "hors_ue", "", [r"^oracle international\b", r"^oracle america\b"]),
    ("visa", "Visa", "US", "bigtech_hors_ue", "hors_ue", "", [r"^visa international\b"]),
    ("capital_one", "Capital One", "US", "bigtech_hors_ue", "hors_ue", "", [r"^capital one\b"]),
    ("omron", "OMRON", "JP", "bigtech_hors_ue", "hors_ue", "", [r"^omron\b"]),
    ("boe_tech", "BOE Technology", "CN", "bigtech_hors_ue", "hors_ue", "", [r"^boe technology\b"]),
    ("vivo", "Vivo Mobile", "CN", "bigtech_hors_ue", "hors_ue", "", [r"^vivo mobile\b"]),
    ("hikvision", "Hikvision", "CN", "bigtech_hors_ue", "hors_ue", "", [r"\bhikvision\b"]),
    ("stradvision", "StradVision", "KR", "bigtech_hors_ue", "hors_ue", "", [r"^stradvision\b"]),
    ("toshiba", "Toshiba", "JP", "bigtech_hors_ue", "hors_ue", "", [r"\btoshiba\b"]),
    ("zoox", "Zoox (Amazon)", "US", "bigtech_hors_ue", "hors_ue", "", [r"^zoox\b"]),
    ("amazon", "Amazon", "US", "bigtech_hors_ue", "hors_ue", "", [r"^amazon technologies\b"]),
    ("cisco", "Cisco", "US", "bigtech_hors_ue", "hors_ue", "", [r"^cisco technology\b"]),
    ("naver", "Naver (incl. Naver Labs / ex-Xerox Grenoble)", "KR", "bigtech_hors_ue", "hors_ue",
     "Géant sud-coréen ayant repris le Xerox Research Centre Europe de Grenoble (Meylan) en 2017.",
     [r"^naver\b"]),
    ("xerox", "Xerox Corporation", "US", "bigtech_hors_ue", "hors_ue", "", [r"^xerox corporation\b"]),
    ("nvidia", "NVIDIA", "US", "bigtech_hors_ue", "hors_ue", "", [r"^nvidia\b"]),
    ("openai", "OpenAI", "US", "bigtech_hors_ue", "hors_ue", "", [r"^openai\b"]),
    ("uipath", "UiPath", "US", "bigtech_hors_ue", "hors_ue", "", [r"^uipath\b"]),
    ("cambricon", "Cambricon", "CN", "bigtech_hors_ue", "hors_ue", "", [r"\bcambricon\b"]),
    ("sensetime", "SenseTime", "CN", "bigtech_hors_ue", "hors_ue", "", [r"\bsensetime\b"]),
    ("jio", "Jio Platforms", "IN", "bigtech_hors_ue", "hors_ue", "", [r"^jio platforms\b"]),
    ("tornier_stryker", "Stryker / Tornier / Howmedica (USA)", "US", "bigtech_hors_ue", "hors_ue",
     "Groupe medtech américain (chirurgie orthopédique IA) ayant repris le site grenoblois de Tornier.",
     [r"^tornier\b", r"^howmedica osteonics\b", r"^stryker\b"]),
    ("interdigital_us", "InterDigital US (holdings)", "US", "bigtech_hors_ue", "hors_ue", "",
     [r"^interdigital vc holdings inc\b", r"^interdigital patent holdings\b"]),
    ("palantir", "Palantir Technologies", "US", "bigtech_hors_ue", "hors_ue", "", [r"^palantir\b"]),
    ("tsinghua", "Tsinghua University", "CN", "public", "hors_ue", "", [r"\btsinghua university\b"]),
    ("univ_california", "University of California (Regents)", "US", "public", "hors_ue", "", [r"\buniversity of california\b"]),
    ("geoquest", "GeoQuest Systems (SLB Pays-Bas)", "NL", "bigtech_hors_ue", "hors_ue", "", [r"^geoquest systems\b"]),
]

COMPILED_RULES = [
    (cid, label, cc, cat, ctrl, note, [re.compile(rx) for rx in rxs])
    for (cid, label, cc, cat, ctrl, note, rxs) in RULES
]

PUBLIC_KEYWORDS = re.compile(
    r"\b(universit\w*|institut\w*|ecole\w*|cnrs|cea|inria|inserm|hopit\w*|chu|chru|ap hp|centre hospitalier|"
    r"fondation|fraunhofer|max planck|eth|epfl|helmholtz|leibniz|imec|college|school of|academy of|"
    r"ministry|ministere|agence nationale|satt|curie|pasteur|gustave roussy|cirad|inrae|ifremer|cnes|onera|politecnico|technische hochschule)\b"
)

PRIVATE_CORP_RE = re.compile(r"\b(gmbh|inc|llc|ltd|limited|corp|corporation|co ltd|k k|sas|sasu|s a s|sarl|plc|ag|nv|bv)\b")

# Filtre RGPD : detecte les noms individuels (ex. "Wiles, Timothy M.") sans statut de personne morale
PERSON_NAME_RE = re.compile(r"^[A-ZÀ-Ÿ][a-zà-ÿ\-']+(?:\s+[A-ZÀ-Ÿ][a-zà-ÿ\-']+)?,\s+[A-ZÀ-Ÿ][a-zà-ÿ\.]+")
CORP_HINT_RE = re.compile(r"\b(inc|llc|ltd|limited|corp|corporation|gmbh|ag|sa|sas|sasu|sarl|bv|nv|ab|oy|plc|se|spa|srl|co|group|holding|holdings|technologies|technology|systems|labs|laboratories|research|institute|institut|universit|centre|center|fondation|foundation|hospital|hopital|solutions|services|industries|software|electronics|semiconductor|robotics|medical|health|automotive|motors|energy|telecom|communications|network|networks|bank|financial|company|cie)\b", re.I)

def is_individual_person(raw_name):
    s = re.sub(r"\s+", " ", (raw_name or "").replace("\n", " ")).strip()
    if CORP_HINT_RE.search(s):
        return False
    return bool(PERSON_NAME_RE.match(s))

def classify_entity(raw_name, raw_cc):
    clean = re.sub(r"\s+", " ", (raw_name or "").replace("\n", " ")).strip()
    nk = norm_key(clean)
    for cid, label, cc, cat, ctrl, note, rx_list in COMPILED_RULES:
        for rx in rx_list:
            if rx.search(nk):
                return cid, label, cc, cat, ctrl, note
    # Fallback deterministic entity key (normalised name + country)
    # Strip trailing legal forms for mild deduplication
    base = re.sub(r"\b(s a s u|s a s|sasu|sas|sa|sarl|gmbh|ag|inc|llc|ltd|limited|corp|corporation|co|bv|nv|ab|oy|plc|se|spa|srl|e v|k k)\b", "", nk)
    base = re.sub(r"\s+", " ", base).strip() or nk
    cid = f"raw_{raw_cc.lower()}_{base[:42].replace(' ', '_')}"
    if PUBLIC_KEYWORDS.search(nk) and not (PRIVATE_CORP_RE.search(nk) and not re.search(r"\b(universit\w*|hopit\w*|chu|chru|satt)\b", nk)):
        cat = "public"
    elif raw_cc in EU27:
        cat = "industriel"
    else:
        cat = "bigtech_hors_ue"
    ctrl = "fr_souverain" if raw_cc == "FR" else ("ue" if raw_cc in EU27 else "hors_ue")
    return cid, clean, raw_cc or "XX", cat, ctrl, ""

# ==============================================================================
# 1. CHARGEMENT & ANALYSE DU CORPUS OEB (59 826 demandes EP)
# ==============================================================================
print("1. Loading EPO enriched corpus...", flush=True)
records = []
seen_app = set()
with (TRAV / "epo_apps_enriched.jsonl").open("r", encoding="utf-8") as f:
    for line in f:
        if not line.strip():
            continue
        r = json.loads(line)
        if r["app"] in seen_app:
            continue
        seen_app.add(r["app"])
        records.append(r)

ai_recs = [r for r in records if any(d != "quantum_control" for d in r["domains"])]
q_only_recs = [r for r in records if r["domains"] == ["quantum_control"]]
q_all_recs = [r for r in records if "quantum_control" in r["domains"]]

YEARS = [str(y) for y in range(2015, 2027)]
AI_DOMAINS = ["ml_dl", "nlp", "vision", "agents_raisonnement"]

pds_2026 = sorted(r["pub_date"] for r in ai_recs if r["pub_date"].startswith("2026"))
MAX_2026_DATE = pds_2026[-1]
MAX_MD = MAX_2026_DATE[5:]  # '09-09'

print(f"  Total={len(records)} | AI={len(ai_recs)} | Quantum-only={len(q_only_recs)} | Max 2026 date={MAX_2026_DATE}")

# Annual series by domain & blocks (fractional applicant country AND integer presence)
FOCUS_COUNTRIES = ["US", "CN", "JP", "DE", "KR", "FR", "GB", "NL", "SE", "CH", "IN", "IL", "CA", "FI", "IE", "IT", "ES", "BE", "AT", "DK", "KY", "BB"]

def init_yr_bucket():
    return {
        "total": 0, "b1": 0,
        "ml_dl": 0, "nlp": 0, "vision": 0, "agents_raisonnement": 0,
        "quantum_only": 0, "quantum_all": 0,
        "pays_frac": defaultdict(float),
        "pays_entier": defaultdict(int),
        "eu27_frac": 0.0, "eu27_entier": 0,
        "dom_pays_frac": {d: defaultdict(float) for d in AI_DOMAINS},
        "dom_eu27_frac": {d: 0.0 for d in AI_DOMAINS},
    }

annuel = {y: init_yr_bucket() for y in YEARS}
ytd_2025 = init_yr_bucket()
ytd_2026 = init_yr_bucket()
filing_yr_counts = Counter()

# Quantum annual tracking
for r in q_all_recs:
    y = r["pub_date"][:4]
    if y in annuel:
        annuel[y]["quantum_all"] += 1
        if r["domains"] == ["quantum_control"]:
            annuel[y]["quantum_only"] += 1

# Entity tracking
entities = {}  # cid -> stats dict
consol_audit = defaultdict(Counter)  # cid -> Counter(raw_name)
co_depots_public_fr = Counter()  # (pub_id, partner_id) -> count
co_depots_pairs_fr = defaultdict(Counter)

# Sovereignty balance (inventor country vs applicant country)
sov_inv_frac = defaultdict(float)
sov_ap_frac = defaultdict(float)
sov_inv_entier = defaultdict(int)
sov_ap_entier = defaultdict(int)
sov_fuite_pure = defaultdict(int)      # invented in C, 0 applicant from C
sov_captation_pure = defaultdict(int)  # applicant in C, 0 inventor from C
sov_both_valid = 0
sov_eu27 = {"inv_frac": 0.0, "ap_frac": 0.0, "inv_entier": 0, "ap_entier": 0, "fuite_pure": 0, "captation_pure": 0}

fr_leak_by_entity = defaultdict(lambda: {"n": 0, "name": "", "country": "", "cat": "", "ctrl": "", "note": "", "by_dom": Counter(), "sample_titles": []})
fr_leak_dest_country = Counter()
fr_leak_vs_fr_group_subsidiary = Counter()  # 'groupe_etranger' vs 'filiale_groupe_fr'
fr_inflow_by_entity = Counter()  # FR applicant with 0 FR inventor
fr_domain_b1 = {d: {"n": 0, "b1": 0} for d in AI_DOMAINS}
pays_b1 = defaultdict(lambda: {"n": 0, "b1": 0, "n_2015_2022": 0, "b1_2015_2022": 0})
pays_dom_frac = {d: defaultdict(float) for d in AI_DOMAINS}
eu27_dom_frac = {d: 0.0 for d in AI_DOMAINS}
fr_apps_with_inpi_link = 0
fr_apps_total = 0

FR_GROUPS_ABROAD = {"valeo", "stmicro", "thales", "schneider", "safran", "airbus", "dassault_systemes", "sanofi", "loreal", "orange", "renault", "stellantis_fr", "totalenergies", "atos_bull", "idemia", "owkin"}

for r in ai_recs:
    y = r["pub_date"][:4]
    if y not in annuel:
        continue
    fy = (r.get("filing_date") or "")[:4]
    if fy.isdigit():
        filing_yr_counts[fy] += 1

    doms = [d for d in r["domains"] if d in AI_DOMAINS]
    b1 = bool(r["granted_b1"])

    # Fractional applicant country weights
    ap_ccs_list = [a["country"] for a in r["applicants"] if a["country"]]
    ap_ccs_set = set(ap_ccs_list)
    inv_ccs_list = [c for c in r["inventor_countries"] if c]
    inv_ccs_set = set(inv_ccs_list)

    # Update annual + YTD comparable buckets
    targets_b = [annuel[y]]
    if y == "2025" and r["pub_date"][5:] <= MAX_MD:
        targets_b.append(ytd_2025)
    elif y == "2026" and r["pub_date"][5:] <= MAX_MD:
        targets_b.append(ytd_2026)

    for b in targets_b:
        b["total"] += 1
        if b1: b["b1"] += 1
        for d in doms:
            b[d] += 1
        if ap_ccs_set:
            w = 1.0 / len(ap_ccs_set)
            for cc in ap_ccs_set:
                b["pays_frac"][cc] += w
                b["pays_entier"][cc] += 1
                if cc in EU27:
                    b["eu27_frac"] += w
                for d in doms:
                    b["dom_pays_frac"][d][cc] += w
                    if cc in EU27:
                        b["dom_eu27_frac"][d] += w
            if any(cc in EU27 for cc in ap_ccs_set):
                b["eu27_entier"] += 1

    # Domain totals & B1 by country
    if ap_ccs_set:
        w = 1.0 / len(ap_ccs_set)
        for cc in ap_ccs_set:
            for d in doms:
                pays_dom_frac[d][cc] += w
                if cc in EU27:
                    eu27_dom_frac[d] += w
            pays_b1[cc]["n"] += 1
            if b1: pays_b1[cc]["b1"] += 1
            if y <= "2022":
                pays_b1[cc]["n_2015_2022"] += 1
                if b1: pays_b1[cc]["b1_2015_2022"] += 1
        if any(cc in EU27 for cc in ap_ccs_set):
            pays_b1["EU27"]["n"] += 1
            if b1: pays_b1["EU27"]["b1"] += 1
            if y <= "2022":
                pays_b1["EU27"]["n_2015_2022"] += 1
                if b1: pays_b1["EU27"]["b1_2015_2022"] += 1

    if "FR" in ap_ccs_set:
        fr_apps_total += 1
        if r.get("has_fr_family_member"):
            fr_apps_with_inpi_link += 1
        for d in doms:
            fr_domain_b1[d]["n"] += 1
            if b1: fr_domain_b1[d]["b1"] += 1

    # Entity consolidation (deduplicated per patent!)
    app_entities = {}  # cid -> (label, cc, cat, ctrl, note, raw_cc)
    for a in r["applicants"]:
        cid, label, cc, cat, ctrl, note = classify_entity(a["name"], a["country"])
        raw_clean = re.sub(r"\s+", " ", (a["name"] or "").replace("\n", " ")).strip()
        consol_audit[cid][raw_clean] += 1
        if cid not in app_entities:
            app_entities[cid] = (label, cc, cat, ctrl, note, a["country"])

    for cid, (label, cc, cat, ctrl, note, raw_cc) in app_entities.items():
        if cid not in entities:
            entities[cid] = {
                "id": cid, "nom": label, "pays": cc, "cat": cat, "controle": ctrl, "note": note,
                "total": 0, "b1": 0, "n_2015_2022": 0, "b1_2015_2022": 0, "recent_2024_2026": 0,
                "par_annee": {yr: 0 for yr in YEARS},
                "par_dom": {d: 0 for d in AI_DOMAINS},
                "co_depot": 0, "has_fr_inv": 0, "has_fr_ap": 0,
                "samples": [],
            }
        e = entities[cid]
        e["total"] += 1
        if b1: e["b1"] += 1
        if y <= "2022":
            e["n_2015_2022"] += 1
            if b1: e["b1_2015_2022"] += 1
        if y >= "2024":
            e["recent_2024_2026"] += 1
        e["par_annee"][y] += 1
        for d in doms:
            e["par_dom"][d] += 1
        if len(app_entities) > 1:
            e["co_depot"] += 1
        if "FR" in inv_ccs_set:
            e["has_fr_inv"] += 1
        if raw_cc == "FR" or "FR" in ap_ccs_set:
            e["has_fr_ap"] += 1
        # Keep up to 4 most recent verified patent samples with title
        title = r.get("title_fr") or r.get("title_en") or ""
        if title:
            sample = {
                "pub": f"EP{r['pub_num']}{r['pub_kind']}",
                "date": r["pub_date"],
                "b1": b1,
                "doms": doms,
                "title": title[:160],
            }
            if len(e["samples"]) < 4:
                e["samples"].append(sample)
                e["samples"].sort(key=lambda x: x["date"])
            elif sample["date"] > e["samples"][0]["date"]:
                e["samples"][0] = sample
                e["samples"].sort(key=lambda x: x["date"])

    # Public-private French co-filing pairs
    if len(app_entities) > 1:
        cids_in = sorted(app_entities.keys())
        fr_pubs = [c for c in cids_in if app_entities[c][1] == "FR" and app_entities[c][2] == "public"]
        if fr_pubs:
            for p_id in fr_pubs:
                for o_id in cids_in:
                    if o_id != p_id:
                        co_depots_pairs_fr[p_id][o_id] += 1
                        if app_entities[o_id][2] != "public":
                            co_depots_public_fr[(p_id, o_id)] += 1

    # Sovereignty balance (inventor vs applicant country)
    if ap_ccs_set and inv_ccs_set:
        sov_both_valid += 1
        w_ap = 1.0 / len(ap_ccs_set)
        w_inv = 1.0 / len(inv_ccs_set)
        for cc in ap_ccs_set:
            sov_ap_frac[cc] += w_ap
            sov_ap_entier[cc] += 1
            if cc not in inv_ccs_set:
                sov_captation_pure[cc] += 1
        for cc in inv_ccs_set:
            sov_inv_frac[cc] += w_inv
            sov_inv_entier[cc] += 1
            if cc not in ap_ccs_set:
                sov_fuite_pure[cc] += 1

        # EU27 aggregate sovereignty
        eu_ap = [cc for cc in ap_ccs_set if cc in EU27]
        eu_inv = [cc for cc in inv_ccs_set if cc in EU27]
        if eu_ap:
            sov_eu27["ap_frac"] += len(eu_ap) * w_ap
            sov_eu27["ap_entier"] += 1
            if not eu_inv:
                sov_eu27["captation_pure"] += 1
        if eu_inv:
            sov_eu27["inv_frac"] += len(eu_inv) * w_inv
            sov_eu27["inv_entier"] += 1
            if not eu_ap:
                sov_eu27["fuite_pure"] += 1

        # Detailed French sovereignty leak forensics
        if "FR" in inv_ccs_set and "FR" not in ap_ccs_set:
            # Classify whether any applicant is a foreign subsidiary of a French group (e.g. Valeo DE, STMicro CH, Owkin US)
            is_fr_group_sub = any(cid in FR_GROUPS_ABROAD for cid in app_entities)
            fr_leak_vs_fr_group_subsidiary["filiale_ou_flip_fr" if is_fr_group_sub else "groupe_etranger"] += 1
            for cc in ap_ccs_set:
                fr_leak_dest_country[cc] += 1
            for cid, (label, cc, cat, ctrl, note, raw_cc) in app_entities.items():
                if is_individual_person(label):
                    continue
                lk = fr_leak_by_entity[cid]
                lk["n"] += 1
                lk["name"] = label
                lk["country"] = cc
                lk.setdefault("raw_countries", Counter())[raw_cc or cc] += 1
                lk["cat"] = cat
                lk["ctrl"] = ctrl
                lk["note"] = note
                for d in doms:
                    lk["by_dom"][d] += 1
                title = r.get("title_fr") or r.get("title_en") or ""
                if title and len(lk["sample_titles"]) < 3:
                    lk["sample_titles"].append(f"EP{r['pub_num']}: {title[:110]}")

        if "FR" in ap_ccs_set and "FR" not in inv_ccs_set:
            seen_fr_cids = set()
            for a in r["applicants"]:
                if a["country"] == "FR":
                    cid_fr = classify_entity(a["name"], a["country"])[0]
                    if cid_fr not in seen_fr_cids:
                        seen_fr_cids.add(cid_fr)
                        fr_inflow_by_entity[cid_fr] += 1

# Sort entity samples by most recent date & keep top 4
for e in entities.values():
    e["samples"].sort(key=lambda x: x["date"], reverse=True)
    e["samples"] = e["samples"][:4]
    e["taux_b1_pct"] = round(100.0 * e["b1"] / e["total"], 1) if e["total"] else 0.0
    e["taux_b1_matures_pct"] = round(100.0 * e["b1_2015_2022"] / e["n_2015_2022"], 1) if e["n_2015_2022"] >= 5 else None

# ==============================================================================
# 2. MODULE INPI / MESR + SIRENE (Tunnel d'internationalisation & Regions)
# ==============================================================================
print("2. Processing MESR/INPI + SIRENE module...", flush=True)
mesr = json.loads((TRAV / "mesr_inpi_ai_families.json").read_text(encoding="utf-8"))
sirene = json.loads((TRAV / "sirene_cache.json").read_text(encoding="utf-8"))

fam_by_id = {f["nr_famille_docdb"]: f for f in mesr["familles"]}
dems_by_fid = defaultdict(list)
for d in mesr["demandes"]:
    dems_by_fid[d["nr_famille_docdb"]].append(d)
deps_by_fid = defaultdict(list)
for dp in mesr["deposants"]:
    deps_by_fid[dp["nr_famille_docdb"]].append(dp)

def sirene_cat(sinfo):
    if not sinfo or sinfo.get("not_found") or sinfo.get("error"):
        return "non_identifie"
    nj = str(sinfo.get("nature_juridique") or "")
    if sinfo.get("est_service_public") or nj.startswith(("7", "41", "73", "71", "72", "74")):
        return "public"
    cat = sinfo.get("categorie_entreprise")
    if cat == "GE": return "ge"
    if cat == "ETI": return "eti"
    if cat == "PME": return "pme_startup"
    return "non_identifie"

tunnel_total = Counter()
tunnel_by_cat = defaultdict(Counter)
region_fams = defaultdict(set)
mesr_2015_fams = 0
mesr_2015_fr_inpi = 0

for fid, f in fam_by_id.items():
    d1 = (f.get("date_premiere_demande") or "")[:4]
    p1 = (f.get("date_premiere_publication") or "")[:4]
    if not ((d1 and d1 >= "2015") or (p1 and p1 >= "2015")):
        continue
    mesr_2015_fams += 1
    dems = dems_by_fid.get(fid, [])
    auths = set(d.get("autorite_demande") for d in dems if d.get("autorite_demande"))
    has_fr = "FR" in auths
    has_ep = "EP" in auths or f.get("demande_oeb") == "vrai"
    has_wo = "WO" in auths or f.get("demande_internationale") == "vrai"
    has_us = "US" in auths

    # Determine categories & regions from cached SIRENs
    cats = set()
    for dp in deps_by_fid.get(fid, []):
        ss = dp.get("siren")
        if isinstance(ss, str): ss = [ss]
        elif not isinstance(ss, list): ss = []
        for s in ss:
            s = str(s).strip()
            if s in sirene:
                si = sirene[s]
                c = sirene_cat(si)
                if c != "non_identifie":
                    cats.add(c)
                reg = str(si.get("region") or "").strip()
                if reg in REGION_NAMES_INSEE:
                    region_fams[reg].add(fid)

    if has_fr:
        mesr_2015_fr_inpi += 1
        bucket = "fr_etendu_ep_wo_us" if (has_ep or has_wo or has_us) else ("fr_seul" if len(auths) == 1 else "fr_autre_ext")
        tunnel_total[bucket] += 1
        if has_ep: tunnel_total["avec_ep"] += 1
        if has_wo: tunnel_total["avec_wo"] += 1
        if has_us: tunnel_total["avec_us"] += 1
        # Priority order if multi-category: public > ge > eti > pme_startup (or count per category)
        for c in (cats or {"non_identifie"}):
            tunnel_by_cat[c]["total"] += 1
            tunnel_by_cat[c][bucket] += 1
            if has_ep: tunnel_by_cat[c]["avec_ep"] += 1
            if has_wo: tunnel_by_cat[c]["avec_wo"] += 1
            if has_us: tunnel_by_cat[c]["avec_us"] += 1

# ==============================================================================
# 3. MODULE OCDE (IP5 & PCT) + EPO DASHBOARD 2025 (DENOMINATEURS)
# ==============================================================================
print("3. Processing OECD & EPO Dashboard 2025 macro benchmarks...", flush=True)
oecd = json.loads((TRAV / "oecd_patents.json").read_text(encoding="utf-8"))
epo_dash = json.loads((TRAV / "epo_dashboard_2025.json").read_text(encoding="utf-8"))

def oecd_series(auth, measure, role, areas):
    out = {a: {} for a in areas}
    for r in oecd["ai"]:
        if r["authority"] == auth and r["measure"] == measure and r["role"] == role and r["area"] in out:
            out[r["area"]][str(r["year"])] = round(r["value"], 1)
    return out

OECD_AREAS = ["FRA", "DEU", "EU27_2020", "USA", "CHN", "JPN", "KOR", "GBR", "NLD", "SWE", "CHE", "W"]
oecd_pct_inv = oecd_series("9P50_1", "AP", "INVENTOR", OECD_AREAS)
oecd_ip5_inv = oecd_series("9P50_3", "PF", "INVENTOR", OECD_AREAS)
oecd_ip5_ap = oecd_series("9P50_3", "PF", "APPLICANT", OECD_AREAS)

# AI Intensity at EPO (2016-2025): our EPO AI corpus (fractional applicant) / EPO Dashboard 2025 official total applications
ai_intensity_2016_2025 = []
for cc in ["US", "CN", "KR", "JP", "DE", "FR", "GB", "NL", "SE", "FI", "CH", "IT", "ES", "BE"]:
    dash_yrs = (epo_dash["apps_by_country_2016_2025"].get(cc) or {}).get("years", {})
    tot_10y = sum(dash_yrs.get(str(y), 0) for y in range(2016, 2026))
    tot_2025 = dash_yrs.get("2025", 0)
    ai_10y = sum(annuel[str(y)]["pays_frac"][cc] for y in range(2016, 2026))
    ai_2025 = annuel["2025"]["pays_frac"][cc]
    if tot_10y > 0:
        ai_intensity_2016_2025.append({
            "code": cc, "nom": COUNTRY_NAMES.get(cc, cc),
            "ai_2016_2025": round(ai_10y, 1),
            "total_oeb_2016_2025": tot_10y,
            "intensite_10ans_pct": round(100.0 * ai_10y / tot_10y, 2),
            "ai_2025": round(ai_2025, 1),
            "total_oeb_2025": tot_2025,
            "intensite_2025_pct": round(100.0 * ai_2025 / tot_2025, 2) if tot_2025 else 0.0,
        })
ai_intensity_2016_2025.sort(key=lambda x: -x["intensite_2025_pct"])

# ==============================================================================
# 4. ASSEMBLAGE DES STRUCTURES FINALES (sortie/donnees.json & sortie/deposants.json)
# ==============================================================================

# 4a. Serie annuelle 2015-2026 + YTD comparable
annuel_out = []
for y in YEARS:
    b = annuel[y]
    annuel_out.append({
        "annee": y,
        "partiel": y == "2026",
        "total": b["total"],
        "b1": b["b1"],
        "ml_dl": b["ml_dl"],
        "nlp": b["nlp"],
        "vision": b["vision"],
        "agents_raisonnement": b["agents_raisonnement"],
        "quantum_only": b["quantum_only"],
        "quantum_all": b["quantum_all"],
        "blocs": {
            "US": round(b["pays_frac"]["US"], 1),
            "CN": round(b["pays_frac"]["CN"], 1),
            "EU27": round(b["eu27_frac"], 1),
            "DE": round(b["pays_frac"]["DE"], 1),
            "FR": round(b["pays_frac"]["FR"], 1),
            "JP": round(b["pays_frac"]["JP"], 1),
            "KR": round(b["pays_frac"]["KR"], 1),
            "GB": round(b["pays_frac"]["GB"], 1),
        },
        "blocs_par_dom": {
            d: {
                "US": round(b["dom_pays_frac"][d]["US"], 1),
                "CN": round(b["dom_pays_frac"][d]["CN"], 1),
                "EU27": round(b["dom_eu27_frac"][d], 1),
                "DE": round(b["dom_pays_frac"][d]["DE"], 1),
                "FR": round(b["dom_pays_frac"][d]["FR"], 1),
            }
            for d in AI_DOMAINS
        },
    })

def ytd_summary(b):
    return {
        "total": b["total"],
        "ml_dl": b["ml_dl"], "nlp": b["nlp"], "vision": b["vision"], "agents_raisonnement": b["agents_raisonnement"],
        "US": round(b["pays_frac"]["US"], 1), "CN": round(b["pays_frac"]["CN"], 1),
        "EU27": round(b["eu27_frac"], 1), "DE": round(b["pays_frac"]["DE"], 1), "FR": round(b["pays_frac"]["FR"], 1),
    }

y25_s, y26_s = ytd_summary(ytd_2025), ytd_summary(ytd_2026)
ytd_comp = {
    "cutoff": MAX_2026_DATE,
    "y2025": y25_s,
    "y2026": y26_s,
    "delta_pct": {k: round(100.0 * (y26_s[k] - y25_s[k]) / y25_s[k], 1) if y25_s[k] else 0.0 for k in y25_s},
}

# 4b. Pays classement complet (2015-2026) + RTA (Avantage Technologique Revele)
tot_ai = len(ai_recs)
tot_dom = {d: sum(annuel[y][d] for y in YEARS) for d in AI_DOMAINS}
tot_dom_sum = sum(tot_dom.values())

pays_ranking = []
for cc in FOCUS_COUNTRIES + ["EU27"]:
    if cc == "EU27":
        frac_tot = sum(annuel[y]["eu27_frac"] for y in YEARS)
        ent_tot = sum(annuel[y]["eu27_entier"] for y in YEARS)
        frac_2025 = annuel["2025"]["eu27_frac"]
        frac_2026 = annuel["2026"]["eu27_frac"]
        dom_f = {d: round(eu27_dom_frac[d], 1) for d in AI_DOMAINS}
    else:
        frac_tot = sum(annuel[y]["pays_frac"][cc] for y in YEARS)
        ent_tot = sum(annuel[y]["pays_entier"][cc] for y in YEARS)
        frac_2025 = annuel["2025"]["pays_frac"][cc]
        frac_2026 = annuel["2026"]["pays_frac"][cc]
        dom_f = {d: round(pays_dom_frac[d][cc], 1) for d in AI_DOMAINS}
    dom_sum_c = sum(dom_f.values()) or 1.0
    rta = {
        d: round((dom_f[d] / dom_sum_c) / (tot_dom[d] / tot_dom_sum), 2)
        for d in AI_DOMAINS
    }
    b1_i = pays_b1[cc]
    pays_ranking.append({
        "code": cc, "nom": COUNTRY_NAMES.get(cc, cc), "est_ue27": cc in EU27,
        "total_frac": round(frac_tot, 1),
        "total_entier": ent_tot,
        "part_monde_pct": round(100.0 * frac_tot / tot_ai, 2),
        "y2025_frac": round(frac_2025, 1),
        "y2026_frac": round(frac_2026, 1),
        "taux_b1_pct": round(100.0 * b1_i["b1"] / b1_i["n"], 1) if b1_i["n"] else 0.0,
        "taux_b1_matures_pct": round(100.0 * b1_i["b1_2015_2022"] / b1_i["n_2015_2022"], 1) if b1_i["n_2015_2022"] else 0.0,
        "par_dom_frac": dom_f,
        "rta": rta,
    })

# 4c. Bilan de souverainete (Invente ici vs Detenu ici)
SOV_COUNTRIES = ["FR", "DE", "GB", "NL", "SE", "CH", "FI", "IT", "ES", "IE", "EU27", "US", "CN", "JP", "KR", "IN", "IL", "CA"]
souverainete_pays = []
for cc in SOV_COUNTRIES:
    if cc == "EU27":
        inv_f, ap_f = sov_eu27["inv_frac"], sov_eu27["ap_frac"]
        inv_e, ap_e = sov_eu27["inv_entier"], sov_eu27["ap_entier"]
        fuite, capt = sov_eu27["fuite_pure"], sov_eu27["captation_pure"]
    else:
        inv_f, ap_f = sov_inv_frac[cc], sov_ap_frac[cc]
        inv_e, ap_e = sov_inv_entier[cc], sov_ap_entier[cc]
        fuite, capt = sov_fuite_pure[cc], sov_captation_pure[cc]
    solde_f = ap_f - inv_f
    solde_pct = round(100.0 * solde_f / inv_f, 1) if inv_f > 0 else 0.0
    taux_fuite = round(100.0 * fuite / inv_e, 1) if inv_e > 0 else 0.0
    taux_capt = round(100.0 * capt / ap_e, 1) if ap_e > 0 else 0.0
    souverainete_pays.append({
        "code": cc, "nom": COUNTRY_NAMES.get(cc, cc),
        "invente_frac": round(inv_f, 1), "detenu_frac": round(ap_f, 1),
        "solde_frac": round(solde_f, 1), "solde_pct": solde_pct,
        "invente_entier": inv_e, "detenu_entier": ap_e,
        "fuite_pure": fuite, "taux_fuite_pct": taux_fuite,
        "captation_pure": capt, "taux_captation_pct": taux_capt,
    })

# Top foreign entities patenting French-invented AI
fr_fuites_top = sorted(
    [
        {
            "id": cid, "nom": v["name"], "pays": v["country"],
            "pays_depot": v["raw_countries"].most_common(1)[0][0] if v.get("raw_countries") else v["country"],
            "cat": v["cat"], "controle": v["ctrl"],
            "note": v["note"], "est_filiale_groupe_fr": cid in FR_GROUPS_ABROAD,
            "nb": v["n"], "par_dom": dict(v["by_dom"]), "exemples": v["sample_titles"],
        }
        for cid, v in fr_leak_by_entity.items()
    ],
    key=lambda x: -x["nb"]
)[:30]

# Top FR-domiciled entities filing patents with 0 FR inventor (explains apparent net balance!)
fr_inflow_top = [
    {
        "id": cid, "nom": entities[cid]["nom"], "cat": entities[cid]["cat"],
        "controle": entities[cid]["controle"], "nb": cnt,
        "total_entite": entities[cid]["total"],
    }
    for cid, cnt in fr_inflow_by_entity.most_common(15)
    if cid in entities
]

# 4d. France 3 moteurs (Industriels souverains vs Recherche publique vs Startups/PME vs Filiales etrangeres en France)
fr_entities_all = [e for e in entities.values() if e["pays"] == "FR" or e["id"] in ("valeo", "stmicro", "owkin")]
# Strict FR-domiciled breakdown by counting unique patents per category (using raw applicant country == FR)
fr_cat_apps = defaultdict(set)
fr_ctrl_apps = defaultdict(set)
for r in ai_recs:
    fr_aps = [a for a in r["applicants"] if a["country"] == "FR"]
    if not fr_aps:
        continue
    for a in fr_aps:
        cid, label, cc, cat, ctrl, note = classify_entity(a["name"], a["country"])
        fr_cat_apps[cat].add(r["app"])
        fr_ctrl_apps[ctrl].add(r["app"])

# 4e. Top 250 consolidated entities for interactive explorer (all top FR + top EU + top Global)
all_sorted = sorted(entities.values(), key=lambda x: -x["total"])
fr_top = [e for e in all_sorted if e["pays"] == "FR" and e["total"] >= 3][:90]
eu_top = [e for e in all_sorted if e["pays"] in EU27 and e["pays"] != "FR" and e["total"] >= 10][:80]
world_top = [e for e in all_sorted if e["pays"] not in EU27 and e["total"] >= 30][:95]
# Merge deduplicated, also force-include notable frontier AI players even if <30
must_include = {"openai", "aleph_alpha", "lighton", "zama", "owkin", "pasqal", "prophesee", "wandercraft", "snips", "extrality", "datakalab", "max_planck", "epfl", "eth_zurich", "inria", "inserm"}
selected_ids = {e["id"] for e in (fr_top + eu_top + world_top)} | (must_include & set(entities.keys()))
deposants_index = sorted([entities[cid] for cid in selected_ids], key=lambda x: -x["total"])

# Top co-depots public-prive en France
co_depots_top = [
    {
        "public_id": p_id, "public_nom": entities[p_id]["nom"],
        "partenaire_id": o_id, "partenaire_nom": entities[o_id]["nom"],
        "partenaire_cat": entities[o_id]["cat"], "partenaire_pays": entities[o_id]["pays"],
        "nb": cnt,
    }
    for (p_id, o_id), cnt in co_depots_public_fr.most_common(25)
    if p_id in entities and o_id in entities
]

# Regional distribution France (MESR/INPI + SIRENE)
regions_fr = sorted(
    [{"code": code, "nom": REGION_NAMES_INSEE[code], "familles": len(fset)} for code, fset in region_fams.items()],
    key=lambda x: -x["familles"]
)
tot_reg_links = sum(r["familles"] for r in regions_fr) or 1
for r in regions_fr:
    r["part_pct"] = round(100.0 * r["familles"] / tot_reg_links, 1)

# Consolidation audit summary (show the most fragmented entities before/after)
consol_examples = []
for cid in ["cea", "cnrs", "thales", "idemia", "inria", "inserm", "valeo", "renault", "stellantis_fr", "alphabet", "siemens", "baidu", "huawei", "tencent", "samsung", "fraunhofer", "alibaba"]:
    if cid in entities:
        raws = consol_audit[cid].most_common(6)
        consol_examples.append({
            "id": cid, "nom": entities[cid]["nom"], "total_consolide": entities[cid]["total"],
            "nb_variantes": len(consol_audit[cid]),
            "top_variantes": [{"brut": k, "n": v} for k, v in raws],
        })

# Assemble master JSON
donnees = {
    "meta": {
        "titre": "Souveraineté IA : qui dépose vraiment les brevets d'intelligence artificielle en France et en Europe (2015-2026) ?",
        "date_edition": "2026-12-30",
        "oeb_docdb_cutoff": MAX_2026_DATE,
        "oeb_rtb_cutoff": "2026-12-28",
        "total_oeb_extraits": len(records),
        "total_oeb_ia": tot_ai,
        "total_oeb_b1": sum(annuel[y]["b1"] for y in YEARS),
        "quantum_all": len(q_all_recs),
        "quantum_only_purges": len(q_only_recs),
        "quantum_hybride_conserves": len(q_all_recs) - len(q_only_recs),
        "sov_couverture_n": sov_both_valid,
        "sov_couverture_pct": round(100.0 * sov_both_valid / tot_ai, 2),
        "mesr_familles_2015_plus": mesr_2015_fams,
        "mesr_familles_fr_inpi": mesr_2015_fr_inpi,
        "sirene_enrichis": len(sirene),
        "deposants_indexes": len(deposants_index),
    },
    "synthese": {
        "total_ia": tot_ai,
        "part_fr_pct": next(p["part_monde_pct"] for p in pays_ranking if p["code"] == "FR"),
        "part_eu27_pct": next(p["part_monde_pct"] for p in pays_ranking if p["code"] == "EU27"),
        "part_us_pct": next(p["part_monde_pct"] for p in pays_ranking if p["code"] == "US"),
        "part_cn_pct": next(p["part_monde_pct"] for p in pays_ranking if p["code"] == "CN"),
        "part_de_pct": next(p["part_monde_pct"] for p in pays_ranking if p["code"] == "DE"),
        "fr_total_entier": fr_apps_total,
        "fr_avec_membre_inpi": fr_apps_with_inpi_link,
        "fr_part_membre_inpi_pct": round(100.0 * fr_apps_with_inpi_link / fr_apps_total, 1) if fr_apps_total else 0.0,
        "par_domaine": {d: tot_dom[d] for d in AI_DOMAINS},
        "ytd_comparable": ytd_comp,
    },
    "annuel": annuel_out,
    "depots_par_annee_filing": {str(y): filing_yr_counts.get(str(y), 0) for y in range(2013, 2027)},
    "pays": pays_ranking,
    "intensite_ia_oeb": ai_intensity_2016_2025,
    "souverainete": {
        "pays": souverainete_pays,
        "fr_fuite_decomposition": dict(fr_leak_vs_fr_group_subsidiary),
        "fr_fuite_destinations": [{"code": cc, "nom": COUNTRY_NAMES.get(cc, cc), "nb": n} for cc, n in fr_leak_dest_country.most_common(12)],
        "fr_fuites_top_acteurs": fr_fuites_top,
        "fr_inflow_top_acteurs": fr_inflow_top,
    },
    "france": {
        "par_categorie_entier": {k: len(v) for k, v in fr_cat_apps.items()},
        "par_controle_entier": {k: len(v) for k, v in fr_ctrl_apps.items()},
        "top_deposants": [e for e in deposants_index if e["pays"] == "FR"][:40],
        "top_public": [e for e in deposants_index if e["pays"] == "FR" and e["cat"] == "public"][:15],
        "top_startups": [e for e in deposants_index if e["pays"] == "FR" and e["cat"] == "startup_pme"][:20],
        "top_industriels": [e for e in deposants_index if e["pays"] == "FR" and e["cat"] == "industriel"][:25],
        "co_depots_public_prive": co_depots_top,
        "dom_b1": fr_domain_b1,
        "inpi_tunnel_total": dict(tunnel_total),
        "inpi_tunnel_par_cat": {k: dict(v) for k, v in tunnel_by_cat.items()},
        "regions_inpi_sirene": regions_fr,
    },
    "europe_top_public": [e for e in deposants_index if e["pays"] in EUROPE_EPO and e["cat"] == "public"][:15],
    "europe_top_global": [e for e in deposants_index if e["pays"] in EUROPE_EPO][:30],
    "monde_top": deposants_index[:30],
    "frontier_labs": [
        {"nom": "OpenAI (US)", "ep_ia": entities["openai"]["total"] if "openai" in entities else 0, "note": "5 demandes EP publiées (Openai Opco, LLC)."},
        {"nom": "Aleph Alpha (DE)", "ep_ia": entities["aleph_alpha"]["total"] if "aleph_alpha" in entities else 0, "note": "4 demandes EP publiées."},
        {"nom": "LightOn (FR)", "ep_ia": entities["lighton"]["total"] if "lighton" in entities else 0, "note": "1 demande EP publiée (calcul optique/IA)."},
        {"nom": "Mistral AI (FR)", "ep_ia": 0, "note": "0 demande EP publiée au 9 sept. 2026 (stratégie poids ouverts et secret d'affaires, délai légal de 18 mois)."},
        {"nom": "Anthropic (US)", "ep_ia": 0, "note": "0 demande EP publiée au 9 sept. 2026 (ne pas confondre avec Anthropics Technology Ltd, société britannique d'édition photo)."},
        {"nom": "Hugging Face (FR/US)", "ep_ia": 0, "note": "0 demande EP publiée au 9 sept. 2026 (modèle plateforme open source)."},
    ],
    "oecd": {
        "pct_inventeur_2015_2024": oecd_pct_inv,
        "ip5_inventeur_2015_2022": oecd_ip5_inv,
        "ip5_deposant_2015_2022": oecd_ip5_ap,
    },
    "consolidation_exemples": consol_examples,
}

(SORTIE / "donnees.json").write_text(json.dumps(donnees, ensure_ascii=False, indent=2), encoding="utf-8")
(SORTIE / "deposants.json").write_text(json.dumps(deposants_index, ensure_ascii=False), encoding="utf-8")
(SORTIE / "consolidation_log.json").write_text(json.dumps(consol_examples, ensure_ascii=False, indent=2), encoding="utf-8")

# Print full executive dashboard summary for verification!
print("\n" + "=" * 72)
print("EXECUTIVE SUMMARY (100% VERIFIED FROM RAW DATA)")
print("=" * 72)
print(f"Total EP AI applications (2015 -> {MAX_2026_DATE}): {tot_ai:,} (B1 granted: {donnees['meta']['total_oeb_b1']:,})")
print(f"Quantum G06N10 purged: {len(q_only_recs):,} pure quantum (total G06N10={len(q_all_recs):,})")
print(f"YTD comparable (Jan 1 - {MAX_MD}): 2025={y25_s['total']} vs 2026={y26_s['total']} ({ytd_comp['delta_pct']['total']:+.1f}%)")
print(f"  YTD by domain: ML={ytd_comp['delta_pct']['ml_dl']:+.1f}% | NLP={ytd_comp['delta_pct']['nlp']:+.1f}% | Vision={ytd_comp['delta_pct']['vision']:+.1f}% | Agents={ytd_comp['delta_pct']['agents_raisonnement']:+.1f}%")
print(f"  YTD by block: US={ytd_comp['delta_pct']['US']:+.1f}% | CN={ytd_comp['delta_pct']['CN']:+.1f}% | EU27={ytd_comp['delta_pct']['EU27']:+.1f}% | DE={ytd_comp['delta_pct']['DE']:+.1f}% | FR={ytd_comp['delta_pct']['FR']:+.1f}%")

print("\nTop 10 Countries (fractional EP AI 2015-2026):")
for p in pays_ranking[:10]:
    print(f"  {p['code']:4s} {p['nom']:26s} | frac={p['total_frac']:7.1f} ({p['part_monde_pct']:5.2f}%) | B1_mat={p['taux_b1_matures_pct']:4.1f}% | RTA={p['rta']}")
p_eu = next(p for p in pays_ranking if p["code"] == "EU27")
print(f"  EU27 {p_eu['nom']:26s} | frac={p_eu['total_frac']:7.1f} ({p_eu['part_monde_pct']:5.2f}%) | B1_mat={p_eu['taux_b1_matures_pct']:4.1f}% | RTA={p_eu['rta']}")

print("\nSovereignty Balance (Invented here vs Owned here, EP AI 2015-2026):")
for s in souverainete_pays:
    if s["code"] in ("FR", "DE", "GB", "NL", "SE", "CH", "IE", "EU27", "US", "CN", "JP", "KR"):
        print(f"  {s['code']:4s} | inv={s['invente_frac']:7.1f} | own={s['detenu_frac']:7.1f} | solde={s['solde_pct']:+6.1f}% | fuite_pure={s['fuite_pure']:4d} ({s['taux_fuite_pct']:4.1f}%) | capt={s['captation_pure']:4d} ({s['taux_captation_pct']:4.1f}%)")

print("\nFrance Leak Decomposition:", dict(fr_leak_vs_fr_group_subsidiary))
print("Top 12 Foreign Entities filing FR-invented AI:")
for x in fr_fuites_top[:12]:
    print(f"  {x['nb']:4d} | {x['pays']:2s} | fr_sub={str(x['est_filiale_groupe_fr']):5s} | {x['nom']}")

print("\nTop 20 French Consolidated Applicants (EP AI 2015-2026):")
for i, e in enumerate(donnees["france"]["top_deposants"][:20], 1):
    print(f"  {i:2d}. {e['total']:4d} | {e['cat']:11s} | {e['controle']:20s} | B1={e['taux_b1_pct']:4.1f}% | {e['nom']}")

print("\nFrance Control Breakdown (unique FR-applicant patents):", donnees["france"]["par_controle_entier"])
print("France Category Breakdown (unique FR-applicant patents):", donnees["france"]["par_categorie_entier"])

print("\nTop 10 European Public Research Labs (EP AI 2015-2026):")
for i, e in enumerate(donnees["europe_top_public"][:10], 1):
    print(f"  {i:2d}. {e['total']:4d} | {e['pays']:2s} | {e['nom']}")

print("\nINPI -> International Tunnel (MESR/PATSTAT 2015+):")
print("  Total:", dict(tunnel_total))
for k, v in tunnel_by_cat.items():
    tot_k = v["total"] or 1
    print(f"  {k:15s}: n={v['total']:4d} | FR_seul={v['fr_seul']:4d} ({100*v['fr_seul']/tot_k:4.1f}%) | EP={v['avec_ep']:4d} ({100*v['avec_ep']/tot_k:4.1f}%) | WO={v['avec_wo']:4d} ({100*v['avec_wo']/tot_k:4.1f}%)")

print("\nTop 6 French Regions (MESR/INPI + SIRENE):", regions_fr[:6])
print("\nTop 8 AI Intensity 2025 (AI / Total EP apps):", [(x["code"], x["intensite_2025_pct"], x["ai_2025"], x["total_oeb_2025"]) for x in ai_intensity_2016_2025[:8]])
