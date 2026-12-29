"""
05_enrich_sirene.py
Enrichit les acheteurs et titulaires des marches IA verifies (apres double controle)
via l'API officielle Recherche d'Entreprises (Annuaire des Entreprises / INSEE SIRENE)
avec cache local, anonymisation RGPD des entrepreneurs individuels (EI),
et classification transparente des familles d'acheteurs et de prestataires.
"""
import json, os, re, time, urllib.request, urllib.parse, gzip
from collections import Counter

TRAVAIL = r"C:\Dev\_donnees\commande-publique-ia\travail"
CACHE_PATH = os.path.join(TRAVAIL, "sirene_cache.json")

# Known official French public entities whose SIRET may be closed/restructured or absent from SIRENE API
MANUAL_ENTITIES = {
    "13001540700013": {
        "nom_complet": "Ministère des Armées - Plate-forme Commissariat Ouest (ACIM)",
        "nature_juridique": "7120", "categorie_entreprise": "GE", "activite_principale": "84.22Z",
        "region": "53", "departement": "35", "est_administration": True, "est_entrepreneur_individuel": False,
        "date_creation": "2011-01-01",
    },
    "13001651200019": {
        "nom_complet": "Ministère des Armées - Secrétariat général pour l'administration (SGA)",
        "nature_juridique": "7120", "categorie_entreprise": "GE", "activite_principale": "84.22Z",
        "region": "11", "departement": "75", "est_administration": True, "est_entrepreneur_individuel": False,
        "date_creation": "2012-01-01",
    },
    "15000079200013": {
        "nom_complet": "Ministère des Armées - Centre national de soutien opérationnel (CNSO)",
        "nature_juridique": "7120", "categorie_entreprise": "GE", "activite_principale": "84.22Z",
        "region": "24", "departement": "45", "est_administration": True, "est_entrepreneur_individuel": False,
        "date_creation": "2010-01-01",
    },
    "15300003900054": {
        "nom_complet": "Ministère des Armées - Entité d'achat services communs",
        "nature_juridique": "7120", "categorie_entreprise": "GE", "activite_principale": "84.22Z",
        "region": "11", "departement": "75", "est_administration": True, "est_entrepreneur_individuel": False,
        "date_creation": "2010-01-01",
    },
    "15700008400051": {
        "nom_complet": "Ministère des Armées - Direction générale de l'armement (DGA)",
        "nature_juridique": "7120", "categorie_entreprise": "GE", "activite_principale": "84.22Z",
        "region": "11", "departement": "75", "est_administration": True, "est_entrepreneur_individuel": False,
        "date_creation": "2010-01-01",
    },
}

REGIONS_INSEE = {
    "01": "Guadeloupe", "02": "Martinique", "03": "Guyane", "04": "La Réunion", "06": "Mayotte",
    "11": "Île-de-France", "24": "Centre-Val de Loire", "27": "Bourgogne-Franche-Comté",
    "28": "Normandie", "32": "Hauts-de-France", "44": "Grand Est", "52": "Pays de la Loire",
    "53": "Bretagne", "75": "Nouvelle-Aquitaine", "76": "Occitanie",
    "84": "Auvergne-Rhône-Alpes", "93": "Provence-Alpes-Côte d'Azur", "94": "Corse",
}

DEP_TO_REG = {
    "75":"11","77":"11","78":"11","91":"11","92":"11","93":"11","94":"11","95":"11",
    "18":"24","28":"24","36":"24","37":"24","41":"24","45":"24",
    "21":"27","25":"27","39":"27","58":"27","70":"27","71":"27","89":"27","90":"27",
    "14":"28","27":"28","50":"28","61":"28","76":"28",
    "02":"32","59":"32","60":"32","62":"32","80":"32",
    "08":"44","10":"44","51":"44","52":"44","54":"44","55":"44","57":"44","67":"44","68":"44","88":"44",
    "44":"52","49":"52","53":"52","72":"52","85":"52",
    "22":"53","29":"53","35":"53","56":"53",
    "16":"75","17":"75","19":"75","23":"75","24":"75","33":"75","40":"75","47":"75","64":"75","79":"75","86":"75","87":"75",
    "09":"76","11":"76","12":"76","30":"76","31":"76","32":"76","34":"76","46":"76","48":"76","65":"76","66":"76","81":"76","82":"76",
    "01":"84","03":"84","07":"84","15":"84","26":"84","38":"84","42":"84","43":"84","63":"84","69":"84","73":"84","74":"84",
    "04":"93","05":"93","06":"93","13":"93","83":"93","84":"93",
    "2A":"94","2B":"94","20":"94",
    "971":"01","972":"02","973":"03","974":"04","976":"06",
}

def load_cache():
    if os.path.exists(CACHE_PATH):
        with open(CACHE_PATH, encoding="utf-8") as f:
            return json.load(f)
    return {}

def save_cache(cache):
    with open(CACHE_PATH, "w", encoding="utf-8") as f:
        json.dump(cache, f, ensure_ascii=False)

def query_sirene(ident):
    ident = re.sub(r"\D", "", str(ident or ""))
    if len(ident) < 9:
        return None
    if ident in MANUAL_ENTITIES:
        return MANUAL_ENTITIES[ident]
    for q in ([ident, ident[:9]] if len(ident) >= 14 else [ident[:9]]):
        url = f"https://recherche-entreprises.api.gouv.fr/search?q={q}&page=1&per_page=1"
        for attempt in range(3):
            try:
                req = urllib.request.Request(url, headers={"User-Agent": "agent-ia-pro-observatoire/1.0", "Accept-Encoding": "gzip"})
                with urllib.request.urlopen(req, timeout=15) as r:
                    raw = r.read()
                    if raw[:2] == b"\x1f\x8b":
                        raw = gzip.decompress(raw)
                    data = json.loads(raw.decode("utf-8"))
                results = data.get("results") or []
                if results:
                    res = results[0]
                    # Verify siren matches!
                    if res.get("siren") == q[:9]:
                        siege = res.get("siege") or {}
                        comp = res.get("complements") or {}
                        return {
                            "siren": res.get("siren"),
                            "nom_complet": res.get("nom_complet"),
                            "nom_raison_sociale": res.get("nom_raison_sociale"),
                            "nature_juridique": res.get("nature_juridique"),
                            "categorie_entreprise": res.get("categorie_entreprise"),
                            "tranche_effectif_salarie": res.get("tranche_effectif_salarie"),
                            "activite_principale": res.get("activite_principale"),
                            "date_creation": res.get("date_creation"),
                            "region": siege.get("region"),
                            "departement": siege.get("departement"),
                            "commune": siege.get("libelle_commune"),
                            "est_administration": bool(comp.get("est_administration")),
                            "est_entrepreneur_individuel": bool(comp.get("est_entrepreneur_individuel")) or str(res.get("nature_juridique") or "") == "1000",
                            "est_service_public": comp.get("est_service_public"),
                            "est_association": bool(comp.get("est_association")),
                            "est_organisme_formation": bool(comp.get("est_organisme_formation")),
                            "est_qualiopi": bool(comp.get("est_qualiopi")),
                            "est_finess": bool(comp.get("est_finess")),
                            "est_uai": bool(comp.get("est_uai")),
                        }
                break
            except urllib.error.HTTPError as e:
                if e.code == 429:
                    time.sleep(1.0 + attempt)
                    continue
                break
            except Exception:
                time.sleep(0.5)
                continue
        time.sleep(0.16)
    return {}

def classify_buyer(ach, s_info):
    if ach.get("centrale_reattribuee"):
        return "centrales_achat"
    nom = (ach.get("nom") or (s_info or {}).get("nom_complet") or "").lower()
    cat = (ach.get("categorie") or "").lower()
    nj = str((s_info or {}).get("nature_juridique") or "")
    siren = re.sub(r"\D", "", str(ach.get("id") or ""))[:9]

    # 1. Centrales d'achat publiques (identifiees explicitement : crucial pour ne pas confondre plafonds nationaux et achats directs)
    if siren in ("130005010", "776056467", "924435951", "130018096", "187500095", "130025463", "130002223") or re.search(
        r"(réseau des acheteurs hospitaliers|\bresah\b|\bugap\b|union des groupements d['’]achats|\bcanut\b|centrale d['’]achat|\buniha\b|\bcaih\b|direction des achats de l['’]état|gip maximilien|sipperec|sigeif|catp)",
        nom,
    ):
        return "centrales_achat"

    # 2. Hopitaux, CHU, GHT et sante (ne PAS utiliser est_finess seul : France TV, Mairie d'Antony, Rennes Metropole et CNAV ont des creches/EHPAD FINESS)
    if cat == "établissement hospitalier" or nj in ("7364", "7366") or re.search(
        r"(centre hospitalier|h[oô]pit(?:al|aux)|\bchu\b|\bchru\b|ap-hp|ap-hm|hospices civils|unicancer|lutte contre le cancer|institut curie|gustave roussy|établissement français du sang|etablissement francais du sang|\befs\b|agence régionale de santé|agence regionale de sante|agence du num[ée]rique en sant[ée]|plateforme des donn[ée]es de sant[ée]|health data hub|sant[ée] publique france|haute autorit[ée] de sant[ée]|\bght\b|ehpad|epsm|\bch de |\bch d'|institut national du cancer|\binca\b|mipih|sih |groupement hospitalier)",
        nom,
    ):
        return "hopitaux_sante"

    # 3. Universites, grandes ecoles et organismes de recherche (nj 7383 EPSCP / 7384 EPST uniquement, PAS 7389 EPA generique comme CNSA ou ASP)
    if nj in ("7383", "7384") or re.search(
        r"(universit[ée]|\bcnrs\b|centre national de la recherche|\binria\b|\binserm\b|\binrae\b|\bcea\b|commissariat à l['’]énergie atomique|\bcnes\b|\bgenci\b|calcul intensif|\bonera\b|\bifremer\b|\bbrgm\b|\bcirad\b|\bird\b|\behess\b|\bcnam\b|conservatoire national des arts|institut polytechnique|école nationale|ecole nationale|école normale|ecole normale|école centrale|ecole centrale|école des |ecole des |institut mines|imt |sciences po|sorbonne|agroparistech|crous|acad[ée]mie|rectorat|lyc[ée]e|coll[èe]ge|inspe|comue|communaut[ée] d['’]universit|campus|institut national des sciences|institut national de recherche|ensta|ensam|ensae|ensai|centrale sup[ée]lec)",
        nom,
    ):
        return "universites_recherche"

    # 4. Etat et ministeres
    if cat == "état" or nj in ("7111", "7112", "7113", "7120", "7150", "7160", "7171", "7172", "7179", "7190") or re.search(
        r"(minist[èe]re|secr[ée]tariat g[ée]n[ée]ral|direction g[ée]n[ée]rale|direction interminist[ée]rielle|dinum|pr[ée]fecture|premier ministre|assembl[ée]e nationale|s[ée]nat|cour des comptes|conseil d['’][ée]tat|conseil constitutionnel|d[ée]fenseur des droits|autorit[ée] de|commissariat des arm[ée]es|plate-forme commissariat|pfc |arm[ée]es|gendarmerie|police nationale|dgfip|douanes|dreal|ddt |ddtm|drieat|sgami|sgar|dsaf|service hydrographique|shom|insee)",
        nom,
    ):
        return "etat_ministeres"

    # 5. Collectivites territoriales, EPCI, syndicats, OPH
    if cat in ("commune", "groupement de communes", "département", "région", "syndicat mixte", "département outre-mer") or nj in (
        "7210", "7220", "7225", "7229", "7230", "7343", "7344", "7346", "7348", "7353", "7354", "7355", "7361", "7362", "7363", "7371", "7372", "7373"
    ) or re.search(
        r"(commune de |commune d['’]|ville de |ville d['’]|mairie|d[ée]partement |conseil d[ée]partemental|r[ée]gion |conseil r[ée]gional|m[ée]tropole|communaut[ée] d['’]|communaut[ée] de communes|eurom[ée]tropole|collectivit[ée] |syndicat mixte|syndicat d[ée]partemental|\bsdis\b|service d[ée]partemental d['’]incendie|office public de l['’]habitat|\boph\b|hlm|ccas|mdph|îles?-de-france mobilit[ée]s|ile-de-france mobilit[ée]s|sytral|tiss[ée]o|rtm |agglo|agglom[ée]ration)",
        nom,
    ):
        return "collectivites"

    # 6. Operateurs de l'Etat, EPIC, organismes sociaux et autres organismes publics
    return "operateurs_ep"

# Supplier ecosystem patterns (transparent, auditable ruleset)
HYPERSCALER_RE = re.compile(
    r"(\bmicrosoft\b|\bgoogle\b|\bamazon\b|\baws\b|\bibm\b|international business machines|\boracle\b|\bsalesforce\b|\bnvidia\b|\bpalantir\b|\bopenai\b|\banthropic\b|\bservicenow\b|\bcisco\b|\bdell\b|hewlett[- ]packard|\bhpe\b|\blenovo\b|\bvmware\b|\bsnowflake\b|\bdatabricks\b|\bsplunk\b|\bsas institute\b|\badobe\b|\bmeta\b|\bc3\.ai\b|\bscale ai\b|\bcohere\b|\bperplexity\b|\bdeepl\b|\belevenlabs\b)",
    re.I,
)

STARTUP_PME_IA_RE = re.compile(
    r"(\bmistral ai\b|\bnabla\b|\bgleamer\b|\bincepto\b|\bkiro\b|\brebrain\b|\bdrugoptimal\b|\btandem health\b|\bpraxysante\b|\blighton\b|\bowkin\b|\bdataiku\b|\bekimetrics\b|\bquantmetry\b|\bartefact\b|\btheodo\b|\bla javaness\b|\bpurecontrol\b|\bdiadeep\b|\bbeneylu\b|\bedinnov\b|\bchapsvision\b|\bprobabl\b|\bdust\b|\bdydu\b|\bwikit\b|\bzaion\b|\billuin\b|\bprisme\.ai\b|\bvialytics\b|\bvidetics\b|\btwo-i\b|\bwintics\b|\bdatakalab\b|\bopta lp\b|\bartelys\b|\bdatactivist\b|\bseenovate\b|\bclevy\b|\bpos[ée]idon\b|\bmilvue\b|\bazmed\b|\btherapixel\b|\bpixyl\b|\bvolta medical\b|\bimplicity\b|\bcardiologs\b|\bbrainomix\b|\baidoc\b|\barterys\b|\bcraft ai\b|\bsaagie\b|\boctopeek\b|\bbotmind\b|\balcmeon\b|\balcm[ée]on\b|\bxxii\b|\bneuralk\b|\bgiskard\b|\bgladia\b|\bmylegitech\b|\bpreligens\b|\bshift technology\b|\bhugging face\b|\bsipearl\b|\bvsora\b|\blinca\b|\bnumalis\b|\bnam\.r\b|\bnamr\b|\bprevision\.io\b|\byseop\b|\bbertin it\b|\bami software\b|\bblueway\b|\bdathena\b|\bkairos\b|\bsynapse d[ée]veloppement\b|\bscaleway\b|\bovh\b|\boutscale\b|\balicante\b|\balyce\b|\bbioceanor\b|\bmy medical assistant\b|\bethik-ia\b|\bsancare\b|\bcollective thinking\b|\bnodeus\b|\bqwam\b|\bbeewant\b|\bmagic lemp\b|\bmaestria innovation\b|\bdatakeen\b|\bq['’]emotion\b|\bcitilog\b|\boffroad\b)",
    re.I,
)

ESN_CONSEIL_RE = re.compile(
    r"(\bcapgemini\b|\bsogeti\b|\batos\b|\beviden\b|\bbull\b|\bsopra steria\b|\bsopra\b|\borange business\b|\borange\b|\bthales\b|\bcomputacenter\b|\beconocom\b|\baccenture\b|\bcgi france\b|\bcgi\b|\bwavestone\b|\bsia partners\b|\bsia conseil\b|\bonepoint\b|\bodima\b|\bbearingpoint\b|\btalan\b|\bdevoteam\b|\balten\b|\binetum\b|\bgfi\b|\bdeloitte\b|\bpwc\b|pricewaterhouse|\bernst & young\b|\bernst et young\b|\bey\b|\bkpmg\b|\bmckinsey\b|\bboston consulting\b|\bbcg\b|\bbain & company\b|\bkeyrus\b|\bklee\b|\bmc2i\b|\bmicropole\b|\bniji\b|\bsqli\b|\bhardis\b|\bsmile\b|\bgroupe open\b|\bopen\b|\bluminess\b|\bjems\b|\bcom network\b|\bscc france\b|\bbechtle\b|\bneurones\b|\baubay\b|\binfotel\b|\bscalian\b|\bexakis\b|\bcrayon\b|\binsight\b|\bsoftwareone\b|\bpartenor\b|\brhapsodies\b|\bvaleuriad\b|\bforvis mazars\b|\bmazars\b|\bmetapolis\b|\boct[o] technology\b|\bocto\b|\bextia\b|\bworldline\b|\bcs group\b|\bairbus defence\b|\bairbus protect\b|\bsfr business\b|\bbouygues telecom\b|\bspi[e] ics\b|\bspie\b|\bvin[c]i energies\b|\baxians\b|\bproservia\b|\bmanpower\b|\brandstad\b|\bserco\b|\bpublicis\b|\bhavas\b|\bsapient\b|\bdxc\b|\bkyndryl\b|\bntt data\b|\btata consultancy\b|\binfosys\b|\bwipro\b|\bcognizant\b|\bclaranet\b|\beurogroup\b|\bspinpart\b|\bweavy\b|\bquanteam\b|\baedian\b|\bpositivethinking\b|\binycom\b|\bsofteam\b|\bdocaposte\b|\bakabi\b|\bdataloi\b|\blvyy\b|\balerion avocats\b|\bctrl-a\b|\bcabinet lavoix\b|\batout pi\b|\beasyit\b|\bbacknet\b|\bsfeir\b|\bwemanity\b|\bamaris\b)",
    re.I,
)

EDITEUR_MEDTECH_RE = re.compile(
    r"(\bdoctolib\b|\bphilips\b|\bge medical\b|\bge healthcare\b|\bgeneral electric\b|\bmedtronic\b|\bsiemens\b|\bdedalus\b|\bmaincare\b|\bberger[- ]levrault\b|\bdassault syst[èe]mes\b|\bsap france\b|\bsap\b|\besri\b|\bparatronic\b|\bbouygues [ée]nergies\b|\beiffage\b|\bveolia\b|\bsuez\b|\bcoloplast\b|\bstryker\b|\bolympus\b|\bfujifilm\b|\bcanon medical\b|\bagfa\b|\bsectra\b|\bcerner\b|\bnuance\b|\bmedsquare\b|\bsoftway\b|\benovacom\b|\bcomputer engineering\b|\bmips\b|\binfologic\b|\bsepteo\b|\blefe[bv]vre\b|\bstrada\b|\bvisativ\b|\bcir[i]l\b|\bjvs\b|\bmgdis\b|\bcosoluce\b|\balfresco\b|\bopen text\b|\bopentext\b|\bverint\b|\bnice systems\b|\bgenesys\b|\bavaya\b|\bdiabolocom\b|\baxis communications\b|\bmilestone\b|\bgenetec\b|\bbosch\b|\bhoneywell\b|\bschneider electric\b|\bderichebourg\b|\bserfim\b|\btts\b|trafic transport|\bcascination\b|\bvaisala\b|\broche diagnostics\b|\bagilent\b)",
    re.I,
)

FORMATION_RE = re.compile(
    r"(\borsys\b|\bascent\b|\bcegos\b|\bdemos\b|\bm2i\b|lefebvre dalloz|openclassrooms|\bjedha\b|\ble wagon\b|\bsimplon\b|\bdata scientest\b|\bdatascientest\b|\bwild code\b|\bironhack\b|\bformation\b|\binstitut\b|\birt\b|\b[ée]cole\b|\buniversit[ée]\b|\bcnfpt\b|\bcci\b|\bchambre de commerce\b|\bafpa\b|\bgreta\b|\bcnam\b|\bhec\b|\bessec\b|\bescp\b|\bpolytechnique\b|\bcentrale\b|\bmines\b|\bsciences po\b|\bina\b|\bcap form\b|\bfrancis lefebvre\b|\beditions legislatives\b|\bc\.e\.r\.f\b)",
    re.I,
)

def classify_supplier(tit, s_info):
    nom = (tit.get("nom") or (s_info or {}).get("nom_complet") or "").strip()
    if not nom:
        return "autre_non_identifie"
    cat = (tit.get("categorie") or (s_info or {}).get("categorie_entreprise") or "").upper()
    naf = ((s_info or {}).get("activite_principale") or tit.get("activite_code") or "").replace(".", "").upper()
    nj = str((s_info or {}).get("nature_juridique") or "")
    cre = str((s_info or {}).get("date_creation") or "")
    cre_yr = int(cre[:4]) if len(cre) >= 4 and cre[:4].isdigit() else 0

    if HYPERSCALER_RE.search(nom):
        return "hyperscaler_bigtech"
    if STARTUP_PME_IA_RE.search(nom):
        return "startup_pme_ia"
    if ESN_CONSEIL_RE.search(nom):
        return "esn_conseil"
    if EDITEUR_MEDTECH_RE.search(nom):
        return "editeur_industriel"
    if (s_info or {}).get("est_administration") or nj.startswith("7") or nj.startswith("92"):
        return "formation_academique"
    if FORMATION_RE.search(nom) or naf.startswith("855") or naf.startswith("854"):
        return "formation_academique"

    # NAF + size heuristic for remaining companies
    # Pure IT consulting / ESN / engineering (GE or ETI)
    if cat in ("GE", "ETI") and (naf.startswith("6202") or naf.startswith("7022") or naf.startswith("6201") or naf.startswith("6203") or naf.startswith("6209")):
        return "esn_conseil"
    # Software publisher / MedTech / Industrial (GE or ETI)
    if cat in ("GE", "ETI"):
        return "editeur_industriel"
    # PME in software publishing / AI programming / R&D created >= 2010 -> startup/PME IA or editeur
    if (cat == "PME" or cat == "") and (naf.startswith("5829") or naf.startswith("6201") or naf.startswith("7219") or naf.startswith("6311")):
        if cre_yr >= 2012 or re.search(r"(\bia\b|\bai\b|data|bot|neural|algo|vision|analytics|smart|cloud|tech|labs?\b|digital|cyber)", nom, re.I):
            return "startup_pme_ia"
        return "editeur_industriel"
    # PME consulting / IT services
    if naf.startswith("6202") or naf.startswith("7022") or naf.startswith("6209") or naf.startswith("7112"):
        if re.search(r"(\bia\b|\bai\b|data|ml\b|analytics|algo)", nom, re.I) and cre_yr >= 2014:
            return "startup_pme_ia"
        return "esn_conseil"
    if (s_info or {}).get("est_organisme_formation"):
        return "formation_academique"
    return "autre_non_identifie"

def run_enrichment(verified_path, out_path):
    with open(verified_path, encoding="utf-8") as f:
        contracts = json.load(f)

    cache = load_cache()
    ids_needed = set()
    for c in contracts:
        aid = re.sub(r"\D", "", str(c["acheteur"].get("id") or ""))
        if len(aid) >= 9 and aid not in cache:
            ids_needed.add(aid)
        for t in c.get("titulaires", []):
            tid = re.sub(r"\D", "", str(t.get("id") or ""))
            if len(tid) >= 9 and tid not in cache:
                ids_needed.add(tid)

    print(f"Contracts to enrich: {len(contracts)} | New SIRET/SIREN to query in SIRENE: {len(ids_needed)} (cached: {len(cache)})", flush=True)
    t0 = time.time()
    for idx, ident in enumerate(sorted(ids_needed), 1):
        cache[ident] = query_sirene(ident) or {}
        if idx % 50 == 0 or idx == len(ids_needed):
            save_cache(cache)
            print(f"  SIRENE progress: {idx}/{len(ids_needed)} ({time.time()-t0:.1f}s)", flush=True)

    # Enrich each contract
    ei_masked = 0
    for c in contracts:
        aid = re.sub(r"\D", "", str(c["acheteur"].get("id") or ""))
        a_info = MANUAL_ENTITIES.get(aid) or cache.get(aid) or {}
        if not c["acheteur"].get("nom") and a_info.get("nom_complet"):
            c["acheteur"]["nom"] = a_info["nom_complet"]
        # Clean stray mojibake/punctuation in buyer names
        if c["acheteur"].get("nom"):
            c["acheteur"]["nom"] = re.sub(r"\s+", " ", c["acheteur"]["nom"].replace("¿", "-")).strip()
        # Fill region & departement if missing
        dep = c["acheteur"].get("departement_code") or a_info.get("departement") or ""
        if dep and len(dep) == 1:
            dep = "0" + dep
        reg_code = c["acheteur"].get("region_code") or a_info.get("region") or DEP_TO_REG.get(dep, "")
        reg_nom = c["acheteur"].get("region_nom") or REGIONS_INSEE.get(str(reg_code), "")
        c["acheteur"]["departement_code"] = dep
        c["acheteur"]["region_code"] = str(reg_code)
        c["acheteur"]["region_nom"] = reg_nom
        c["acheteur"]["nature_juridique"] = a_info.get("nature_juridique") or ""
        c["acheteur"]["famille"] = classify_buyer(c["acheteur"], a_info)

        # Enrich titulaires + RGPD mask for EI (Entreprise Individuelle)
        for t in c.get("titulaires", []):
            tid = re.sub(r"\D", "", str(t.get("id") or ""))
            t_info = cache.get(tid) or {}
            if not t.get("nom") and t_info.get("nom_complet"):
                t["nom"] = t_info["nom_complet"]
            is_ei = bool(t_info.get("est_entrepreneur_individuel")) or str(t_info.get("nature_juridique") or "") == "1000"
            t["est_ei"] = is_ei
            t["sirene_cat"] = t_info.get("categorie_entreprise") or t.get("categorie") or ""
            t["sirene_naf"] = t_info.get("activite_principale") or t.get("activite_code") or ""
            t["date_creation"] = t_info.get("date_creation") or ""
            t["famille"] = classify_supplier(t, t_info)
            if is_ei:
                t["nom_public"] = "Prestataire indépendant (EI)"
                t["id_public"] = ""
                ei_masked += 1
            else:
                raw_n = re.sub(r"\s*\(\s*\)\s*$", "", (t.get("nom") or "").strip())
                raw_n = re.sub(r"\s+", " ", raw_n).strip()
                if raw_n.upper() == "ALYCE":
                    raw_n = "Alyce"
                t["nom_public"] = raw_n or "Titulaire non renseigné"
                t["id_public"] = tid[:9] if tid else ""

    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(contracts, f, ensure_ascii=False)

    print(f"Enrichment complete -> {out_path} | EI masked for RGPD: {ei_masked}", flush=True)
    print("Buyer families:", Counter(c["acheteur"]["famille"] for c in contracts))
    print("Supplier families (first titulaire):", Counter((c["titulaires"][0]["famille"] if c["titulaires"] else "autre_non_identifie") for c in contracts))

if __name__ == "__main__":
    run_enrichment(
        os.path.join(TRAVAIL, "decp_verified_double_control.json"),
        os.path.join(TRAVAIL, "decp_enriched.json"),
    )
