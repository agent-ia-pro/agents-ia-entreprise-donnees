"""
06_build_dataset.py
Produit les jeux de donnees analytiques complets (sortie/donnees.json) et l'index
de l'explorateur interactif (sortie/explorateur.json) a partir de :
  - travail/decp_enriched.json (545 marches consolides, double controle + SIRENE + RGPD)
  - travail/boamp_verified.json (700 avis BOAMP IA 2020-2026 verifies)
  - travail/decp_baseline.json (1 761 015 marches DECP 2020-2026)
  - travail/audit_metrics.json & travail/dedup_log.json
Aucun chiffre n'est saisi en dur : tout est calcule depuis les fichiers de travail.
"""
import json, os, re, statistics
from collections import Counter, defaultdict

BASE = r"C:\Dev\_donnees\commande-publique-ia"
TRAVAIL = os.path.join(BASE, "travail")
SORTIE = os.path.join(BASE, "sortie")
os.makedirs(SORTIE, exist_ok=True)

with open(os.path.join(TRAVAIL, "decp_enriched.json"), encoding="utf-8") as f:
    contracts = json.load(f)
with open(os.path.join(TRAVAIL, "boamp_verified.json"), encoding="utf-8") as f:
    boamp = json.load(f)
with open(os.path.join(TRAVAIL, "decp_baseline.json"), encoding="utf-8") as f:
    baseline = json.load(f)
with open(os.path.join(TRAVAIL, "audit_metrics.json"), encoding="utf-8") as f:
    audit = json.load(f)
with open(os.path.join(TRAVAIL, "dedup_log.json"), encoding="utf-8") as f:
    dedup_log = json.load(f)

ANNEES = ["2020", "2021", "2022", "2023", "2024", "2025", "2026"]

FAMILLES_ACHETEUR = [
    ("centrales_achat", "Centrales d'achat publiques"),
    ("operateurs_ep", "Opérateurs de l'État et établissements publics"),
    ("etat_ministeres", "État et ministères"),
    ("collectivites", "Collectivités territoriales et métropoles"),
    ("hopitaux_sante", "Hôpitaux, CHU et établissements de santé"),
    ("universites_recherche", "Universités et organismes de recherche"),
]

FAMILLES_PRESTATAIRE = [
    ("esn_conseil", "ESN, conseil et intégrateurs"),
    ("startup_pme_ia", "Startups et PME IA"),
    ("editeur_industriel", "Éditeurs logiciels, MedTech et industriels"),
    ("hyperscaler_bigtech", "Hyperscalers et géants tech (direct)"),
    ("formation_academique", "Organismes de formation et recherche publique"),
    ("autre_non_identifie", "Autres et titulaires non renseignés"),
]

CAS_USAGE_META = [
    ("sante_imagerie_ia", "Santé, imagerie et aide au diagnostic"),
    ("infra_calcul_plateformes", "Calcul GPU, plateformes et MLOps"),
    ("ia_generative_agents", "IA générative, assistants et agents IA"),
    ("data_predictif_decision", "Data science, prédiction et pilotage"),
    ("formation_conseil_gouvernance", "Formation, conseil et gouvernance IA"),
    ("vision_securite_terrain", "Vision par ordinateur, voirie et sécurité"),
    ("autre_ia_recherche", "Recherche IA, R&D et autres cas"),
    ("transcription_langue_accessibilite", "Voix, transcription et langues"),
]

REGIONS_META = [
    ("11", "Île-de-France"),
    ("84", "Auvergne-Rhône-Alpes"),
    ("93", "Provence-Alpes-Côte d'Azur"),
    ("76", "Occitanie"),
    ("75", "Nouvelle-Aquitaine"),
    ("52", "Pays de la Loire"),
    ("53", "Bretagne"),
    ("32", "Hauts-de-France"),
    ("44", "Grand Est"),
    ("28", "Normandie"),
    ("27", "Bourgogne-Franche-Comté"),
    ("24", "Centre-Val de Loire"),
    ("94", "Corse"),
    ("01", "Guadeloupe"),
    ("02", "Martinique"),
    ("03", "Guyane"),
    ("04", "La Réunion"),
    ("06", "Mayotte"),
]

def classify_contract_type(c):
    """Distinction rigoureuse :
    - centrale_achat : accord-cadre ou marche porte par une centrale d'achat publique (Resah, CANUT, UGAP, UniHA...)
    - marche_ferme : marche subséquent (idAccordCadre renseigne ou 'marche subsequent' dans l'objet) ou marche classique
    - accord_cadre_direct : accord-cadre ou SAD porte directement par un acheteur public (plafond pluriannuel)
    """
    if c["acheteur"]["famille"] == "centrales_achat":
        return "centrale_achat"
    obj_l = (c.get("objet") or "").lower()
    nat_l = (c.get("nature") or "").lower()
    if c.get("idAccordCadre") or re.search(r"march[ée] subs[ée]quent|\bms\s+\d|bon[s]? de commande", obj_l):
        return "marche_ferme"
    if "accord-cadre" in nat_l or "accord-cadre" in obj_l or "accord cadre" in obj_l or "système d'acquisition" in obj_l or "système d’acquisition" in obj_l:
        return "accord_cadre_direct"
    return "marche_ferme"

def classify_agent_subtype(c):
    """Sous-categorie pour les marches is_agent_ia == True (IA generative, chatbots et agents IA)."""
    obj = (c.get("objet") or "").lower()
    tits = " ".join((t.get("nom_public") or "").lower() for t in c.get("titulaires", []))
    txt = obj + " " + tits
    if re.search(r"(compte[- ]rendu|cr médicaux|cr medicaux|ia ambiante|nabla|praxysante|tandem health|m[ée]dicaux|soin|clinique|patient)", txt):
        return "scribes_medicaux"
    if re.search(r"(multi[- ]mod[èe]le|plateforme.*g[ée]n[ée]rative|copilot|chatgpt|mistral|licence.*ia g[ée]n|souverain.*ia g[ée]n|solutions logicielles fond[ée]es.*g[ée]n[ée]rative|orange business.*g[ée]n[ée]rative|com network)", txt):
        return "plateformes_multimodeles"
    if re.search(r"(p[ée]dagogique|enseignement|[ée]duca|beneylu|edinnov|[ée]l[èe]ve|[ée]tudiant|universit)", txt):
        return "assistants_pedagogiques"
    if re.search(r"(chatbot|callbot|voicebot|conversationnel|usager|citoyen|accueil|m['’]chat|la[ïi]cit[ée]|r[ée]ponse aux questions|assistant virtuel|relation client|allocataire)", txt):
        return "chatbots_usagers_agents"
    return "dev_llm_rag_agentique"

AGENT_SUBTYPES = [
    ("plateformes_multimodeles", "Plateformes IA générative multi-modèles et licences"),
    ("scribes_medicaux", "Scribes médicaux et comptes rendus par IA ambiante"),
    ("assistants_pedagogiques", "Assistants pédagogiques IA"),
    ("chatbots_usagers_agents", "Chatbots, callbots et assistants usagers ou agents"),
    ("dev_llm_rag_agentique", "Développements LLM, RAG et workflows agentiques"),
]

for c in contracts:
    c["type_contrat"] = classify_contract_type(c)

def med(vals):
    v = [x for x in vals if x is not None]
    return round(statistics.median(v)) if v else 0

def pct(part, total):
    return round(100.0 * part / total, 1) if total > 0 else 0.0

def scope_subset(scope):
    if scope == "coeur":
        return [c for c in contracts if c["final"]["verdict"] == "IA_COEUR"]
    if scope == "agents":
        return [c for c in contracts if c["final"]["is_agent_ia"]]
    return list(contracts)

def summarize_scope(rows):
    n = len(rows)
    tot = sum(c["montant_consolide"] for c in rows)
    amounts = [c["montant_consolide"] for c in rows]
    buyers = set(c["acheteur"]["nom"] or c["acheteur"]["id"] for c in rows)
    sups = set()
    pme_m_count = 0
    pme_eur = 0.0
    innov_n = 0
    offres = []
    durees = []
    by_tc = {k: {"nb": 0, "montant_eur": 0.0} for k in ("marche_ferme", "accord_cadre_direct", "centrale_achat")}

    for c in rows:
        tc = c["type_contrat"]
        by_tc[tc]["nb"] += 1
        by_tc[tc]["montant_eur"] += c["montant_consolide"]
        if c.get("marcheInnovant") in (True, "true", "True", 1, "1"):
            innov_n += 1
        if c.get("offresRecues") is not None and c["offresRecues"] > 0:
            offres.append(int(c["offresRecues"]))
        if c.get("dureeMois") is not None and c["dureeMois"] > 0:
            durees.append(int(c["dureeMois"]))
        tits = c.get("titulaires") or []
        has_pme = False
        if tits:
            share = c["montant_consolide"] / len(tits)
            for t in tits:
                if t.get("nom_public") and t["nom_public"] != "Titulaire non renseigné":
                    sups.add(t.get("id_public") or t["nom_public"])
                if t.get("sirene_cat") == "PME" or t.get("est_ei"):
                    has_pme = True
                    pme_eur += share
        if has_pme:
            pme_m_count += 1

    for k in by_tc:
        by_tc[k]["montant_eur"] = round(by_tc[k]["montant_eur"])
        by_tc[k]["part_pct"] = pct(by_tc[k]["montant_eur"], tot)

    return {
        "nb_marches": n,
        "montant_eur": round(tot),
        "montant_median_eur": med(amounts),
        "montant_moyen_eur": round(tot / n) if n else 0,
        "nb_acheteurs": len(buyers),
        "nb_titulaires": len(sups),
        "part_pme_marches_pct": pct(pme_m_count, n),
        "part_pme_montant_pct": pct(pme_eur, tot),
        "nb_innovant": innov_n,
        "part_innovant_pct": pct(innov_n, n),
        "offres_mediane": round(statistics.median(offres), 1) if offres else None,
        "offres_moyenne": round(sum(offres) / len(offres), 1) if offres else None,
        "n_offres_renseigne": len(offres),
        "duree_mediane_mois": med(durees),
        "par_type_contrat": by_tc,
    }

# BOAMP annual series
boamp_by_y = {}
for y in ANNEES:
    recs = [r for r in boamp["records"] if (r.get("dateparution") or "")[:4] == y]
    aos = [r for r in recs if r.get("nature") == "APPEL_OFFRE"]
    uniq_keys = set()
    for r in aos:
        cf = (r.get("contractfolderid") or "").strip()
        uniq_keys.add((r.get("nomacheteur") or "", cf if cf else (r.get("objet") or "").lower()[:60]))
    attrs = [r for r in recs if r.get("nature") == "ATTRIBUTION"]
    rects = [r for r in recs if r.get("nature") == "RECTIFICATIF"]
    boamp_by_y[y] = {
        "ao_avis": len(aos),
        "ao_uniques": len(uniq_keys),
        "attributions": len(attrs),
        "rectificatifs": len(rects),
        "total_avis": len(recs),
    }

# Annual series
annuel = []
for y in ANNEES:
    row_y = {"annee": y, "boamp": boamp_by_y[y]}
    for sc in ("coeur", "elargi", "agents"):
        sub = [c for c in scope_subset(sc) if c["annee"] == y]
        row_y[sc] = {
            "nb": len(sub),
            "montant_eur": round(sum(c["montant_consolide"] for c in sub)),
            "ferme_eur": round(sum(c["montant_consolide"] for c in sub if c["type_contrat"] == "marche_ferme")),
            "ac_direct_eur": round(sum(c["montant_consolide"] for c in sub if c["type_contrat"] == "accord_cadre_direct")),
            "centrale_eur": round(sum(c["montant_consolide"] for c in sub if c["type_contrat"] == "centrale_achat")),
        }
    mix_y = [c for c in contracts if c["annee"] == y and c["final"]["verdict"] == "IA_MIXTE"]
    row_y["mixte_seul"] = {"nb": len(mix_y), "montant_eur": round(sum(c["montant_consolide"] for c in mix_y))}
    annuel.append(row_y)

# Buyer families
tot_c = sum(c["montant_consolide"] for c in scope_subset("coeur"))
tot_e = sum(c["montant_consolide"] for c in contracts)
tot_ag = sum(c["montant_consolide"] for c in scope_subset("agents"))

acheteurs_familles = []
for code, nom in FAMILLES_ACHETEUR:
    sub_e = [c for c in contracts if c["acheteur"]["famille"] == code]
    sub_c = [c for c in sub_e if c["final"]["verdict"] == "IA_COEUR"]
    sub_a = [c for c in sub_e if c["final"]["is_agent_ia"]]
    # Top 6 buyers in this family (Elargi + Coeur)
    bmap = defaultdict(lambda: {"nom": "", "region": "", "nb_c": 0, "eur_c": 0.0, "nb_e": 0, "eur_e": 0.0})
    for c in sub_e:
        bn = c["acheteur"]["nom"] or c["acheteur"]["id"]
        bmap[bn]["nom"] = bn
        bmap[bn]["region"] = c["acheteur"]["region_nom"]
        bmap[bn]["nb_e"] += 1
        bmap[bn]["eur_e"] += c["montant_consolide"]
        if c["final"]["verdict"] == "IA_COEUR":
            bmap[bn]["nb_c"] += 1
            bmap[bn]["eur_c"] += c["montant_consolide"]
    top_b = sorted(bmap.values(), key=lambda x: x["eur_e"], reverse=True)[:6]
    for tb in top_b:
        tb["eur_c"] = round(tb["eur_c"]); tb["eur_e"] = round(tb["eur_e"])

    # Use-case mix (Coeur) & supplier mix (Coeur)
    cu_mix = defaultdict(float)
    sp_mix = defaultdict(float)
    for c in sub_c:
        cu_mix[c["final"]["cas_usage"]] += c["montant_consolide"]
        tits = c.get("titulaires") or []
        if tits:
            sh = c["montant_consolide"] / len(tits)
            for t in tits:
                sp_mix[t["famille"]] += sh
        else:
            sp_mix["autre_non_identifie"] += c["montant_consolide"]

    eur_c = sum(c["montant_consolide"] for c in sub_c)
    eur_e = sum(c["montant_consolide"] for c in sub_e)
    eur_a = sum(c["montant_consolide"] for c in sub_a)
    acheteurs_familles.append({
        "code": code, "nom": nom,
        "coeur": {"nb": len(sub_c), "montant_eur": round(eur_c), "part_pct": pct(eur_c, tot_c), "mediane_eur": med([c["montant_consolide"] for c in sub_c]), "nb_acheteurs": len(set(c["acheteur"]["nom"] for c in sub_c))},
        "elargi": {"nb": len(sub_e), "montant_eur": round(eur_e), "part_pct": pct(eur_e, tot_e), "mediane_eur": med([c["montant_consolide"] for c in sub_e]), "nb_acheteurs": len(set(c["acheteur"]["nom"] for c in sub_e))},
        "agents": {"nb": len(sub_a), "montant_eur": round(eur_a), "part_pct": pct(eur_a, tot_ag)},
        "top_acheteurs": top_b,
        "mix_cas_usage_coeur": {k: round(v) for k, v in sorted(cu_mix.items(), key=lambda x: x[1], reverse=True)},
        "mix_prestataires_coeur": {k: round(v) for k, v in sorted(sp_mix.items(), key=lambda x: x[1], reverse=True)},
    })

# Top buyers: centrales vs directs (Coeur & Elargi)
def build_top_buyers(rows, limit=20):
    bm = defaultdict(lambda: {"nom": "", "famille": "", "region": "", "nb": 0, "montant_eur": 0.0, "nb_agents": 0, "cas_principal": Counter()})
    for c in rows:
        bn = c["acheteur"]["nom"] or c["acheteur"]["id"]
        bm[bn]["nom"] = bn
        bm[bn]["famille"] = c["acheteur"]["famille"]
        bm[bn]["region"] = c["acheteur"]["region_nom"]
        bm[bn]["nb"] += 1
        bm[bn]["montant_eur"] += c["montant_consolide"]
        if c["final"]["is_agent_ia"]:
            bm[bn]["nb_agents"] += 1
        bm[bn]["cas_principal"][c["final"]["cas_usage"]] += c["montant_consolide"]
    out = []
    for x in sorted(bm.values(), key=lambda z: z["montant_eur"], reverse=True)[:limit]:
        out.append({
            "nom": x["nom"], "famille": x["famille"], "region": x["region"],
            "nb": x["nb"], "montant_eur": round(x["montant_eur"]),
            "nb_agents": x["nb_agents"],
            "cas_principal": x["cas_principal"].most_common(1)[0][0] if x["cas_principal"] else "",
        })
    return out

top_acheteurs = {
    "centrales_coeur": build_top_buyers([c for c in scope_subset("coeur") if c["acheteur"]["famille"] == "centrales_achat"], 10),
    "centrales_elargi": build_top_buyers([c for c in contracts if c["acheteur"]["famille"] == "centrales_achat"], 10),
    "directs_coeur": build_top_buyers([c for c in scope_subset("coeur") if c["acheteur"]["famille"] != "centrales_achat"], 20),
    "directs_elargi": build_top_buyers([c for c in contracts if c["acheteur"]["famille"] != "centrales_achat"], 20),
}

# Regions (all 18 INSEE regions)
regions = []
for rcode, rnom in REGIONS_META:
    r_all = [c for c in contracts if c["acheteur"]["region_code"] == rcode]
    r_c = [c for c in r_all if c["final"]["verdict"] == "IA_COEUR"]
    r_c_hc = [c for c in r_c if c["acheteur"]["famille"] != "centrales_achat"]
    r_e_hc = [c for c in r_all if c["acheteur"]["famille"] != "centrales_achat"]
    r_ag = [c for c in r_all if c["final"]["is_agent_ia"]]
    top_hc = build_top_buyers(r_e_hc, 1)
    regions.append({
        "code": rcode, "nom": rnom,
        "coeur": {"nb": len(r_c), "montant_eur": round(sum(c["montant_consolide"] for c in r_c))},
        "coeur_hors_centrales": {"nb": len(r_c_hc), "montant_eur": round(sum(c["montant_consolide"] for c in r_c_hc))},
        "elargi": {"nb": len(r_all), "montant_eur": round(sum(c["montant_consolide"] for c in r_all))},
        "elargi_hors_centrales": {"nb": len(r_e_hc), "montant_eur": round(sum(c["montant_consolide"] for c in r_e_hc))},
        "agents": {"nb": len(r_ag), "montant_eur": round(sum(c["montant_consolide"] for c in r_ag))},
        "nb_acheteurs": len(set(c["acheteur"]["nom"] for c in r_all)),
        "top_acheteur_direct": top_hc[0]["nom"] if top_hc else "",
    })
non_loc = [c for c in contracts if not c["acheteur"]["region_code"]]

# Supplier ecosystem families + Flow matrix (Buyer family -> Supplier family)
def supplier_stats(rows):
    tot = sum(c["montant_consolide"] for c in rows)
    fam_eur = defaultdict(float)
    fam_marches = defaultdict(set)
    fam_ents = defaultdict(set)
    sup_detail = defaultdict(lambda: {"nom": "", "siren": "", "famille": "", "cat": "", "eur_partage": 0.0, "plafond_acces": 0.0, "marches": set(), "acheteurs": Counter(), "cas": Counter()})
    flux = {bc: {sc: 0.0 for sc, _ in FAMILLES_PRESTATAIRE} for bc, _ in FAMILLES_ACHETEUR}

    for c in rows:
        bf = c["acheteur"]["famille"]
        tits = c.get("titulaires") or []
        if not tits:
            fam_eur["autre_non_identifie"] += c["montant_consolide"]
            fam_marches["autre_non_identifie"].add(c["uid"])
            flux[bf]["autre_non_identifie"] += c["montant_consolide"]
            continue
        sh = c["montant_consolide"] / len(tits)
        for t in tits:
            sf = t["famille"]
            fam_eur[sf] += sh
            fam_marches[sf].add(c["uid"])
            flux[bf][sf] += sh
            np = t.get("nom_public") or "Titulaire non renseigné"
            if np != "Titulaire non renseigné" and not t.get("est_ei"):
                sk = t.get("id_public") or np
                fam_ents[sf].add(sk)
                d = sup_detail[sk]
                d["nom"] = np
                d["siren"] = t.get("id_public") or ""
                d["famille"] = sf
                d["cat"] = t.get("sirene_cat") or ""
                d["eur_partage"] += sh
                d["plafond_acces"] += c["montant_consolide"]
                d["marches"].add(c["uid"])
                d["acheteurs"][c["acheteur"]["nom"]] += sh
                d["cas"][c["final"]["cas_usage"]] += sh
            elif t.get("est_ei"):
                fam_ents[sf].add("EI_" + c["uid"])

    fams = []
    for code, nom in FAMILLES_PRESTATAIRE:
        e = fam_eur[code]
        top_s = sorted(
            [v for v in sup_detail.values() if v["famille"] == code],
            key=lambda z: z["eur_partage"], reverse=True
        )[:6]
        fams.append({
            "code": code, "nom": nom,
            "montant_eur": round(e), "part_pct": pct(e, tot),
            "nb_marches": len(fam_marches[code]),
            "nb_entreprises": len(fam_ents[code]),
            "top_prestataires": [
                {"nom": x["nom"], "siren": x["siren"], "cat": x["cat"], "montant_partage_eur": round(x["eur_partage"]), "nb_marches": len(x["marches"])}
                for x in top_s
            ],
        })

    top_all = [
        {
            "nom": x["nom"], "siren": x["siren"], "famille": x["famille"], "cat": x["cat"],
            "montant_partage_eur": round(x["eur_partage"]),
            "plafond_acces_eur": round(x["plafond_acces"]),
            "nb_marches": len(x["marches"]),
            "top_acheteur": x["acheteurs"].most_common(1)[0][0] if x["acheteurs"] else "",
            "cas_principal": x["cas"].most_common(1)[0][0] if x["cas"] else "",
        }
        for x in sorted(sup_detail.values(), key=lambda z: z["eur_partage"], reverse=True)[:30]
    ]
    flux_clean = {bc: {sc: round(v) for sc, v in row.items()} for bc, row in flux.items()}
    return fams, top_all, flux_clean

pf_c, top_p_c, flux_c = supplier_stats(scope_subset("coeur"))
pf_e, top_p_e, flux_e = supplier_stats(contracts)
pf_a, top_p_a, _ = supplier_stats(scope_subset("agents"))

# Merge supplier families into unified objects
prestataires_familles = []
for i, (code, nom) in enumerate(FAMILLES_PRESTATAIRE):
    prestataires_familles.append({
        "code": code, "nom": nom,
        "coeur": {k: v for k, v in pf_c[i].items() if k not in ("code", "nom")},
        "elargi": {k: v for k, v in pf_e[i].items() if k not in ("code", "nom")},
        "agents": {k: v for k, v in pf_a[i].items() if k not in ("code", "nom", "top_prestataires")},
    })

# Use cases (8)
cas_usage_list = []
for code, nom in CAS_USAGE_META:
    sub_e = [c for c in contracts if c["final"]["cas_usage"] == code]
    sub_c = [c for c in sub_e if c["final"]["verdict"] == "IA_COEUR"]
    sub_a = [c for c in sub_e if c["final"]["is_agent_ia"]]
    par_an = {}
    for y in ANNEES:
        yc = [c for c in sub_c if c["annee"] == y]
        ye = [c for c in sub_e if c["annee"] == y]
        par_an[y] = {
            "nb_c": len(yc), "eur_c": round(sum(c["montant_consolide"] for c in yc)),
            "nb_e": len(ye), "eur_e": round(sum(c["montant_consolide"] for c in ye)),
        }
    bf_cnt = Counter()
    sf_cnt = Counter()
    for c in sub_c:
        bf_cnt[c["acheteur"]["famille"]] += c["montant_consolide"]
        for t in (c.get("titulaires") or []):
            sf_cnt[t["famille"]] += c["montant_consolide"] / len(c["titulaires"])
    exemples = [
        {
            "annee": c["annee"], "acheteur": c["acheteur"]["nom"],
            "titulaires": ", ".join(t["nom_public"] for t in c.get("titulaires", [])[:3]) or "Non renseigné",
            "montant_eur": round(c["montant_consolide"]),
            "verdict": c["final"]["verdict"],
            "type_contrat": c["type_contrat"],
            "objet": c["objet"][:180],
        }
        for c in sorted(sub_e, key=lambda x: x["montant_consolide"], reverse=True)[:4]
    ]
    eur_c = sum(c["montant_consolide"] for c in sub_c)
    eur_e = sum(c["montant_consolide"] for c in sub_e)
    cas_usage_list.append({
        "code": code, "nom": nom,
        "coeur": {"nb": len(sub_c), "montant_eur": round(eur_c), "part_pct": pct(eur_c, tot_c), "mediane_eur": med([c["montant_consolide"] for c in sub_c])},
        "elargi": {"nb": len(sub_e), "montant_eur": round(eur_e), "part_pct": pct(eur_e, tot_e), "mediane_eur": med([c["montant_consolide"] for c in sub_e])},
        "agents_nb": len(sub_a),
        "par_annee": par_an,
        "famille_acheteur_dominante": bf_cnt.most_common(1)[0][0] if bf_cnt else "",
        "famille_prestataire_dominante": sf_cnt.most_common(1)[0][0] if sf_cnt else "",
        "exemples": exemples,
    })

# Agents IA & GenAI dedicated breakdown
agents_rows = scope_subset("agents")
ag_sub = []
for code, nom in AGENT_SUBTYPES:
    rsub = [c for c in agents_rows if classify_agent_subtype(c) == code]
    e = sum(c["montant_consolide"] for c in rsub)
    ag_sub.append({
        "code": code, "nom": nom, "nb": len(rsub),
        "montant_eur": round(e), "part_pct": pct(e, tot_ag),
        "mediane_eur": med([c["montant_consolide"] for c in rsub]),
        "exemples": [
            {"annee": c["annee"], "acheteur": c["acheteur"]["nom"], "titulaires": ", ".join(t["nom_public"] for t in c.get("titulaires", [])[:2]) or "Non renseigné", "montant_eur": round(c["montant_consolide"]), "objet": c["objet"][:150]}
            for c in sorted(rsub, key=lambda x: x["montant_consolide"], reverse=True)[:3]
        ],
    })

# Contract size tranches
TRANCHES = [
    ("lt_40k", "Moins de 40 k€", 0, 40_000),
    ("40k_100k", "40 k€ à 100 k€", 40_000, 100_000),
    ("100k_500k", "100 k€ à 500 k€", 100_000, 500_000),
    ("500k_2m", "500 k€ à 2 M€", 500_000, 2_000_000),
    ("2m_10m", "2 M€ à 10 M€", 2_000_000, 10_000_000),
    ("ge_10m", "10 M€ et plus", 10_000_000, 1e15),
]
tranches = []
for code, nom, lo, hi in TRANCHES:
    tc_r = [c for c in scope_subset("coeur") if lo <= c["montant_consolide"] < hi]
    te_r = [c for c in contracts if lo <= c["montant_consolide"] < hi]
    tranches.append({
        "code": code, "nom": nom,
        "coeur": {"nb": len(tc_r), "montant_eur": round(sum(c["montant_consolide"] for c in tc_r))},
        "elargi": {"nb": len(te_r), "montant_eur": round(sum(c["montant_consolide"] for c in te_r))},
    })

# Competition & procedures (Elargi + Coeur)
def concurrence_stats(rows):
    proc = Counter(c.get("procedure") or "Non renseignée" for c in rows)
    offres = [int(c["offresRecues"]) for c in rows if c.get("offresRecues") is not None and c["offresRecues"] > 0]
    b_off = {
        "1_offre": sum(1 for o in offres if o == 1),
        "2_3_offres": sum(1 for o in offres if 2 <= o <= 3),
        "4_6_offres": sum(1 for o in offres if 4 <= o <= 6),
        "7_plus": sum(1 for o in offres if o >= 7),
    }
    return {
        "procedures": [{"nom": k, "nb": v, "part_pct": pct(v, len(rows))} for k, v in proc.most_common(6)],
        "offres_buckets": b_off,
        "n_offres_renseigne": len(offres),
        "part_offre_unique_pct": pct(b_off["1_offre"], len(offres)),
    }

# Dedup summary by rule family
dedup_by_rule = defaultdict(lambda: {"nb": 0, "montant_evite_eur": 0})
for d in dedup_log:
    r = d["rule"]
    dedup_by_rule[r]["nb"] += 1
    dedup_by_rule[r]["montant_evite_eur"] += round(d.get("montant_evite", 0))

# Verified Museum of False Positives (real purged DECP traps, verified in travail/)
musee_fp = [
    {"piege": "Codes internes « IA100 à IA900 »", "exemple": "Ville et Métropole de Nice : fourniture de tireuses à bière, chars de carnaval, agence de voyages et magazine municipal", "montant_evite_m": 600.0, "methode": "Purge mécanique + vérification Passe 1"},
    {"piege": "Lots non-IA dans un accord-cadre chapeau", "exemple": "Resah « PACS, RIS, VNA et plateformes d'IA » : Lots 1, 2, 3, 5 (stockage, PACS/RIS sans IA) et Lot 6 (graveurs CD/DVD)", "montant_evite_m": 178.0, "methode": "Double contrôle Passe 2 (objet complet)"},
    {"piege": "Plafonds multi-attributaires répétés par titulaire", "exemple": "MEAE / AEFE (4 × 22,5 M€ ramenés à 22,5 M€) et Nantes Métropole Lot 5 (4 × 2,5 M€ ramenés à 2,5 M€, confirmé BOAMP 24-117855)", "montant_evite_m": 75.0, "methode": "Déduplication D1c + croisement BOAMP eForms"},
    {"piege": "Sigle « VSA » dans les transports scolaires", "exemple": "Oise Mobilité et collectivités : VSA signifie « Véhicule Sans Aménagement », non vidéoprotection algorithmique", "montant_evite_m": 64.0, "methode": "Purge mécanique + audit exhaustif des écartés"},
    {"piege": "Republications de centrales d'achat et cumuls", "exemple": "CANUT Lot 1 republié par CNFPT et Région PACA (20 M€), adhésions CANUT Lot 2 (20,8 M€) et ACIM parent + 9 subséquents (25,3 M€)", "montant_evite_m": 66.1, "methode": "Règles D2 / D2b / D3"},
    {"piege": "Logiciels et homonymes hors IA", "exemple": "ERP hospitalier « Copilote » (15 M€), gants de combat « IA » (interarmées, 713 k€), clips ferroviaires « Pandrol Nabla », « Le Chat Botté » (crèches), béton « RAG » (Réaction Alcali-Granulat)", "montant_evite_m": 25.0, "methode": "Double contrôle sémantique Passe 1 et 2"},
]

donnees = {
    "meta": {
        "date_maj": "2026-12-29",
        "periode": "2020-2026",
        "licence": "CC BY 4.0",
        "decp_total_marches": sum(b["n_marches"] for b in baseline),
        "decp_baseline": baseline,
        "boamp_total_avis_verifies": boamp["total_kept"],
        "boamp_ao_uniques_total": sum(boamp_by_y[y]["ao_uniques"] for y in ANNEES),
        "non_localises_nb": len(non_loc),
        "ei_anonymises_rgpd": sum(1 for c in contracts for t in c.get("titulaires", []) if t.get("est_ei")),
    },
    "entonnoir": {
        **audit,
        "dedup_par_regle": dict(dedup_by_rule),
        "musee_faux_positifs": musee_fp,
    },
    "synthese": {
        "coeur": summarize_scope(scope_subset("coeur")),
        "elargi": summarize_scope(contracts),
        "agents": summarize_scope(scope_subset("agents")),
    },
    "annuel": annuel,
    "acheteurs_familles": acheteurs_familles,
    "top_acheteurs": top_acheteurs,
    "regions": regions,
    "prestataires_familles": prestataires_familles,
    "top_prestataires": {"coeur": top_p_c, "elargi": top_p_e, "agents": top_p_a},
    "flux_acheteur_prestataire": {"coeur": flux_c, "elargi": flux_e},
    "cas_usage": cas_usage_list,
    "agents_ia_detail": {
        "sous_categories": ag_sub,
        "top_marches": [
            {
                "annee": c["annee"], "date": c["dateNotification"],
                "acheteur": c["acheteur"]["nom"], "famille_acheteur": c["acheteur"]["famille"],
                "titulaires": ", ".join(t["nom_public"] for t in c.get("titulaires", [])[:3]) or "Non renseigné",
                "montant_eur": round(c["montant_consolide"]),
                "type_contrat": c["type_contrat"],
                "sous_categorie": classify_agent_subtype(c),
                "objet": c["objet"][:200],
            }
            for c in sorted(agents_rows, key=lambda x: x["montant_consolide"], reverse=True)[:15]
        ],
    },
    "tranches_montant": tranches,
    "concurrence": {"coeur": concurrence_stats(scope_subset("coeur")), "elargi": concurrence_stats(contracts)},
}

# Build compact explorer index (sorted by montant desc)
TC_CODE = {"marche_ferme": "F", "accord_cadre_direct": "A", "centrale_achat": "C"}
explorateur = []
for c in sorted(contracts, key=lambda x: (x["montant_consolide"], x["dateNotification"]), reverse=True):
    tits_compact = [
        [t.get("nom_public") or "Non renseigné", t.get("famille") or "autre_non_identifie", t.get("sirene_cat") or "", 1 if t.get("est_ei") else 0]
        for t in (c.get("titulaires") or [])
    ]
    row = {
        "id": c["id"],
        "d": c["dateNotification"],
        "y": c["annee"],
        "m": round(c["montant_consolide"]),
        "v": "C" if c["final"]["verdict"] == "IA_COEUR" else "M",
        "ag": 1 if c["final"]["is_agent_ia"] else 0,
        "cu": c["final"]["cas_usage"],
        "tc": TC_CODE[c["type_contrat"]],
        "an": c["acheteur"]["nom"] or "Acheteur public",
        "as": (c["acheteur"]["id"] or "")[:9],
        "af": c["acheteur"]["famille"],
        "rg": c["acheteur"]["region_code"] or "",
        "rn": c["acheteur"]["region_nom"] or "Non localisé",
        "dp": c["acheteur"]["departement_code"] or "",
        "ob": (c["objet"] or "")[:500],
        "cpv": c.get("codeCPV") or "",
        "pr": c.get("procedure") or "",
        "du": c.get("dureeMois") or 0,
        "of": c.get("offresRecues") or 0,
        "in": 1 if c.get("marcheInnovant") in (True, "true", "True", 1, "1") else 0,
        "nl": c.get("n_lignes_decp", 1),
        "ts": tits_compact,
    }
    if c.get("montant_brut_avant_subsequents"):
        row["mb"] = round(c["montant_brut_avant_subsequents"])
    if c.get("dedup_note"):
        row["dn"] = c["dedup_note"]
    explorateur.append(row)

with open(os.path.join(SORTIE, "donnees.json"), "w", encoding="utf-8") as f:
    json.dump(donnees, f, ensure_ascii=False, indent=2)
with open(os.path.join(SORTIE, "explorateur.json"), "w", encoding="utf-8") as f:
    json.dump(explorateur, f, ensure_ascii=False, separators=(",", ":"))

print(f"Built sortie/donnees.json ({os.path.getsize(os.path.join(SORTIE, 'donnees.json'))/1024:.1f} KB)")
print(f"Built sortie/explorateur.json ({len(explorateur)} rows, {os.path.getsize(os.path.join(SORTIE, 'explorateur.json'))/1024:.1f} KB)")
print("Synthese Coeur:", json.dumps(donnees["synthese"]["coeur"], ensure_ascii=False))
print("Synthese Elargi:", json.dumps(donnees["synthese"]["elargi"], ensure_ascii=False))
print("Synthese Agents:", json.dumps(donnees["synthese"]["agents"], ensure_ascii=False))
