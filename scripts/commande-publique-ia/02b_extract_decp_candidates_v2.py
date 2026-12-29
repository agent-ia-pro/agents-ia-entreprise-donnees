"""
02b_extract_decp_candidates_v2.py
Extraction propre, exhaustive et auditee des candidats IA dans DECP (2020-2026),
avec pre-filtre conservateur journalise et decoupage en lots pour double controle semantique.
"""
import duckdb, json, os, re, time
from collections import Counter

PARQUET = r"C:\Dev\_donnees\commande-publique-ia\brut\decp.parquet"
OUT_DIR = r"C:\Dev\_donnees\commande-publique-ia\travail"
BATCH_DIR = os.path.join(OUT_DIR, "batches")
os.makedirs(BATCH_DIR, exist_ok=True)

con = duckdb.connect()
t0 = time.time()

TIER_A_RE = (
    r"(intelligence[s]? artificielle[s]?|ia générative|ia generative|\bgenai\b|gen ai"
    r"|machine learning|deep learning|apprentissage automatique|apprentissage profond"
    r"|réseau[x]? de neurones|reseau[x]? de neurones|modèle[s]? de langage|modele[s]? de langage"
    r"|\bllm\b|\bllms\b|chatgpt|openai|\bmistral ai\b|anthropic|microsoft copilot|copilot 365|365 copilot|github copilot|copilot studio"
    r"|agent[s]? ia\b|agent[s]? d'ia|agentique|multi[- ]agent|chatbot|chat bot|callbot|voicebot"
    r"|robot[s]? conversationnel[s]?|agent[s]? conversationnel[s]?|assistant[s]? conversationnel[s]?|assistant[s]? virtuel[s]?|agent[s]? vocal|agents vocaux"
    r"|computer vision|vision par ordinateur|traitement automatique du langage|\bnlp\b"
    r"|vidéoprotection algorithmique|videoprotection algorithmique|vidéosurveillance algorithmique|videosurveillance algorithmique"
    r"|data science|data scientist|dataiku|palantir|speech[- ]to[- ]text|reconnaissance vocale|reconnaissance faciale|reconnaissance d'images"
    r"|génération augmentée|generation augmentee|prompt engineering|ai act|ia act|ia souveraine|compar:ia)"
)

TIER_B_RE = r"(^|[^a-zà-ÿ])(ia|iag|i\.a\.|ai|rag|vsa|copilot)([^a-zà-ÿ]|$)"

TIER_C_RE = (
    r"(algorithmique|algorithme[s]?|détection automatique|detection automatique"
    r"|transcription automatique|traduction automatique|aide au diagnostic"
    r"|analyse prédictive|analyse predictive|maintenance prédictive|maintenance predictive"
    r"|analyse sémantique|analyse semantique|fouille de données|fouille de donnees|text mining|data mining"
    r"|supercalculateur|serveur[s]? gpu|carte[s]? gpu|nvidia h100|nvidia a100|nvidia b200|nvidia dgx|\bh100\b|\ba100\b|\bdgx\b"
    r"|gleamer|milvue|azmed|incepto|owkin|nabla|lighton|preligens|shift technology|chapsvision|probabl|hugging face|elevenlabs|perplexity|midjourney|synthesia|deepl|wikit|zaion|dydu|clevy)"
)

# Pure-play AI companies (word-bounded, no Claranet/Clarac/Coherences/Architecture Artefact)
TIER_D_TIT_RE = (
    r"(\bmistral ai\b|\bopenai\b|\banthropic\b|\blighton\b|\bgleamer\b|\bmilvue\b|\bazmed\b"
    r"|\bincepto\b|\bowkin\b|\bnabla technologies\b|\bpreligens\b|\bshift technology\b|\bdataiku\b|\bpalantir\b"
    r"|\bhugging face\b|\bprobabl\b|\bdust\.tt\b|\bdust sas\b|\bgiskard\b|\bgladia\b|\bkyutai\b"
    r"|\bquantmetry\b|\bekimetrics\b|\boctopeek\b|\bsaagie\b|\bcraft ai\b|\btellmeplus\b|\bdydu\b|\billuin\b"
    r"|\balcméon\b|\balcmeon\b|\bbotmind\b|\bwikit\b|\bzaion\b|\bclevy\b"
    r"|\bbrainomix\b|\baidoc\b|\btherapixel\b|\bpixyl\b|\bvolta medical\b|\bimplicity\b|\bcardiologs\b"
    r"|\bdeepl\b|\bc3\.ai\b|\bscale ai\b|\belevenlabs\b|\bperplexity\b"
    r"|\bvidetics\b|\btwo-i\b|\bwintics\b|\bdatakalab\b|\bxxii\b|\bvsora\b|\bsipearl\b|\bneuralk\b|\bkiro\b|\brebrain\b|\bdrugoptimal\b|\btandem health\b)"
)

query = f"""
WITH filtered_rows AS (
    SELECT
        uid, id, nature,
        acheteur_id, acheteur_nom, acheteur_categorie, acheteur_labels,
        acheteur_commune_code, acheteur_commune_nom, acheteur_departement_code, acheteur_departement_nom,
        acheteur_region_code, acheteur_region_nom, acheteur_population,
        titulaire_id, titulaire_typeIdentifiant, titulaire_nom, titulaire_categorie, titulaire_labels,
        titulaire_activite_code, titulaire_activite_libelle,
        titulaire_commune_nom, titulaire_departement_code, titulaire_region_nom,
        objet, montant, montant_rationalise, montant_anomalie, montant_anomalie_raisons,
        type, codeCPV, procedure, techniques, dureeMois, offresRecues,
        CAST(dateNotification AS VARCHAR) AS dateNotification,
        CAST(datePublicationDonnees AS VARCHAR) AS datePublicationDonnees,
        formePrix, marcheInnovant, considerationsSociales, considerationsEnvironnementales,
        sousTraitanceDeclaree, typeGroupementOperateurs, origineUE, origineFrance,
        lieuExecution_code, lieuExecution_typeCode, idAccordCadre,
        modification_id, sourceDataset,
        regexp_matches(lower(COALESCE(objet, '')), '{TIER_A_RE.replace("'", "''")}') AS hit_a,
        regexp_matches(lower(COALESCE(objet, '')), '{TIER_B_RE.replace("'", "''")}') AS hit_b,
        regexp_matches(lower(COALESCE(objet, '')), '{TIER_C_RE.replace("'", "''")}') AS hit_c,
        regexp_matches(lower(COALESCE(titulaire_nom, '')), '{TIER_D_TIT_RE.replace("'", "''")}') AS hit_d
    FROM read_parquet('{PARQUET}')
    WHERE donneesActuelles = true
      AND SUBSTR(CAST(dateNotification AS VARCHAR), 1, 4) BETWEEN '2020' AND '2026'
),
matching_uids AS (
    SELECT DISTINCT uid FROM filtered_rows WHERE hit_a OR hit_b OR hit_c OR hit_d
)
SELECT f.* FROM filtered_rows f
INNER JOIN matching_uids m ON f.uid = m.uid
ORDER BY uid, modification_id NULLS FIRST, titulaire_id
"""

rows = con.execute(query).fetchall()
cols = [d[0] for d in con.description]

by_uid = {}
for r in rows:
    rec = dict(zip(cols, r))
    uid = rec["uid"]
    if uid not in by_uid:
        by_uid[uid] = {
            "uid": uid, "id": rec["id"], "nature": rec["nature"],
            "objet": rec["objet"] or "",
            "dateNotification": rec["dateNotification"],
            "annee": rec["dateNotification"][:4] if rec["dateNotification"] else None,
            "datePublicationDonnees": rec["datePublicationDonnees"],
            "montant": rec["montant"], "montant_rationalise": rec["montant_rationalise"],
            "montant_anomalie": rec["montant_anomalie"], "montant_anomalie_raisons": rec["montant_anomalie_raisons"],
            "codeCPV": rec["codeCPV"] or "", "procedure": rec["procedure"] or "",
            "techniques": rec["techniques"] or "", "dureeMois": rec["dureeMois"],
            "offresRecues": rec["offresRecues"], "formePrix": rec["formePrix"],
            "marcheInnovant": rec["marcheInnovant"],
            "considerationsSociales": rec["considerationsSociales"],
            "considerationsEnvironnementales": rec["considerationsEnvironnementales"],
            "sousTraitanceDeclaree": rec["sousTraitanceDeclaree"],
            "typeGroupementOperateurs": rec["typeGroupementOperateurs"],
            "origineUE": rec["origineUE"], "origineFrance": rec["origineFrance"],
            "lieuExecution_code": rec["lieuExecution_code"], "idAccordCadre": rec["idAccordCadre"],
            "sourceDataset": rec["sourceDataset"],
            "acheteur": {
                "id": rec["acheteur_id"] or "", "nom": rec["acheteur_nom"] or "",
                "categorie": rec["acheteur_categorie"] or "", "labels": rec["acheteur_labels"] or "",
                "commune_code": rec["acheteur_commune_code"] or "", "commune_nom": rec["acheteur_commune_nom"] or "",
                "departement_code": rec["acheteur_departement_code"] or "", "departement_nom": rec["acheteur_departement_nom"] or "",
                "region_code": rec["acheteur_region_code"] or "", "region_nom": rec["acheteur_region_nom"] or "",
                "population": rec["acheteur_population"],
            },
            "titulaires": [], "tit_keys": set(),
            "hit_a": False, "hit_b": False, "hit_c": False, "hit_d": False,
        }
    g = by_uid[uid]
    g["hit_a"] = g["hit_a"] or bool(rec["hit_a"])
    g["hit_b"] = g["hit_b"] or bool(rec["hit_b"])
    g["hit_c"] = g["hit_c"] or bool(rec["hit_c"])
    g["hit_d"] = g["hit_d"] or bool(rec["hit_d"])
    tkey = (rec["titulaire_id"] or "", rec["titulaire_nom"] or "")
    if tkey not in g["tit_keys"] and (tkey[0] or tkey[1]):
        g["tit_keys"].add(tkey)
        g["titulaires"].append({
            "id": rec["titulaire_id"] or "", "type_id": rec["titulaire_typeIdentifiant"] or "",
            "nom": rec["titulaire_nom"] or "", "categorie": rec["titulaire_categorie"] or "",
            "labels": rec["titulaire_labels"] or "",
            "activite_code": rec["titulaire_activite_code"] or "",
            "activite_libelle": rec["titulaire_activite_libelle"] or "",
            "commune_nom": rec["titulaire_commune_nom"] or "",
            "departement_code": rec["titulaire_departement_code"] or "",
            "region_nom": rec["titulaire_region_nom"] or "",
        })

all_cands = []
for g in by_uid.values():
    g.pop("tit_keys")
    g["tier"] = "A" if g["hit_a"] else ("B" if g["hit_b"] else ("C" if g["hit_c"] else "D"))
    all_cands.append(g)

# Conservative mechanical pre-filter (ONLY provable non-AI homonyms, NEVER drop Tier A or Tier D!)
KEEP_DIGITAL_RE = re.compile(
    r"(intelligence|artificiell|logiciel|numérique|numerique|informatique|algorith|données|donnees|data|chatbot|assistant|copilot|mistral|openai|llm|gpt|nlp|ocr|imagerie|radiolog|diagnostic|formation|audit|conseil|étude|etude|amo|prédicti|predicti|détection|detection|vidéo|video|caméra|camera|vocal|transcri|sémantique|semantique|plateforme|saas|cloud|gpu|serveur|cyber|système d'information|systeme d'information|\bsi\b|\bsia\b|robot|automatis|chat|agent)",
    re.I
)

def mechanical_drop_reason(c):
    if c["hit_a"] or c["hit_d"]:
        return None
    obj = c["objet"]
    lo = obj.lower()
    cpv2 = (c["codeCPV"] or "")[:2]

    # 1. Nice internal codes IA800 / IA900
    if re.search(r"\bIA[89]\d{2}\b", obj):
        return "nice_code_ia800_900"
    # 2. School transport VSA (Vehicule Sans Amenagement)
    if re.search(r"\bvsa\b", lo) and re.search(r"(véhicule sans aménagement|vehicule sans amenagement|transport.*élèves|transport.*scolaire|circuit)", lo):
        return "vsa_transport_scolaire"
    # 3. Roadworks / BTP RAG (Reaction Alcali-Granulat / enrobes / routes)
    if re.search(r"\brag\b", lo) and (cpv2 in ("45", "44", "34") or re.search(r"(couches de roulement|chaussée|chaussee|routes départementales|enrobé|enrobe|béton|beton|voirie|travaux)", lo)):
        return "rag_btp_routes"
    # 4. Hospital legacy software COPILOTE (without microsoft/ia/genai)
    if re.search(r"\bcopilote\b", lo) and not re.search(r"(microsoft|ia\b|intelligence artificielle|générative|generative|m365|365)", lo):
        if re.search(r"(logiciel[s]? copilote|maintenance.*copilote|progiciel copilote|solution copilote|module[s]? copilote)", lo) or "hospitalier" in (c["acheteur"]["nom"] or "").lower() or "hopit" in (c["acheteur"]["nom"] or "").lower() or "ch " in (c["acheteur"]["nom"] or "").lower() or "chu" in (c["acheteur"]["nom"] or "").lower():
            return "legacy_erp_copilote"
    # 5. Circuit / Lot / Bus / Route AI1..AI99 or IA1..IA99 (transport / BTP codes)
    if re.search(r"(circuit|lot|ligne|secteur|tranche|bâtiment|batiment|zone)\s*(n°\s*)?(ai|ia)[- ]?\d+", lo) and not KEEP_DIGITAL_RE.search(lo):
        return "code_lot_circuit_ai_ia"
    # 6. Pure BTP/food/clothing/green-spaces/cleaning/transport/furniture CPV with NO digital/AI hint at all
    if cpv2 in ("45", "03", "15", "18", "34", "39", "44", "55", "60", "77", "90", "92") and not KEEP_DIGITAL_RE.search(lo):
        return f"cpv_{cpv2}_no_digital_signal"
    # 7. English/French "ai" = "j'ai" or Italian/Spanish/Basque/Corsican/Breton place names or "Ai-" when lowercase only and no digital signal
    if c["tier"] == "B" and not re.search(r"(^|[^A-Za-zÀ-ÿ])(IA|IAG|I\.A\.)([^A-Za-zÀ-ÿ]|$)", obj) and not KEEP_DIGITAL_RE.search(lo):
        # Only matched AI/ai/vsa/rag/copilot without IA/IAG and without any digital/tech word
        return "tier_b_non_ia_no_digital"
    # 8. "IA" in non-digital real-estate/works/event/agriculture (e.g. "IA" = Inspection Academique / Insertion par l'Activite / Immeuble...)
    if c["tier"] == "B" and re.search(r"(inspection académique|inspection academique|inspecteur d'académie|dsden|insertion par l'activité|immeuble|réhabilitation|rehabilitation|rénovation|renovation|toiture|chauffage|plomberie|menuiserie|peinture|nettoyage|espaces verts|fourniture de repas|denrées alimentaires|viandes|légumes|boulangerie|blanchisserie)", lo) and not KEEP_DIGITAL_RE.search(lo):
        return "non_digital_domain_text"
    return None

kept = []
dropped = []
drop_counts = Counter()

for c in all_cands:
    reason = mechanical_drop_reason(c)
    if reason:
        c["drop_reason"] = reason
        dropped.append(c)
        drop_counts[reason] += 1
    else:
        kept.append(c)

# Save full raw, kept, and dropped
with open(os.path.join(OUT_DIR, "decp_candidates_v2_all.json"), "w", encoding="utf-8") as f:
    json.dump(all_cands, f, ensure_ascii=False)
with open(os.path.join(OUT_DIR, "decp_candidates_v2_kept.json"), "w", encoding="utf-8") as f:
    json.dump(kept, f, ensure_ascii=False)
with open(os.path.join(OUT_DIR, "decp_candidates_v2_dropped.json"), "w", encoding="utf-8") as f:
    json.dump(dropped, f, ensure_ascii=False)

# Sort kept by montant_rationalise desc so top value contracts are audited first & cleanly batched
kept_sorted = sorted(kept, key=lambda x: (x["montant_rationalise"] or 0), reverse=True)

# Clean old batches
for fn in os.listdir(BATCH_DIR):
    os.remove(os.path.join(BATCH_DIR, fn))

BATCH_SIZE = 160
n_batches = (len(kept_sorted) + BATCH_SIZE - 1) // BATCH_SIZE
for bi in range(n_batches):
    chunk = kept_sorted[bi * BATCH_SIZE : (bi + 1) * BATCH_SIZE]
    bpath = os.path.join(BATCH_DIR, f"batch_{bi+1:02d}.jsonl")
    with open(bpath, "w", encoding="utf-8") as f:
        for c in chunk:
            compact = {
                "uid": c["uid"],
                "id": c["id"],
                "yr": c["annee"],
                "tier": c["tier"],
                "m": round(c["montant_rationalise"] or 0),
                "nat": c["nature"],
                "tech": c["techniques"],
                "cpv": c["codeCPV"],
                "ach": c["acheteur"]["nom"],
                "ach_cat": c["acheteur"]["categorie"],
                "tits": [t["nom"] for t in c["titulaires"][:4]],
                "obj": c["objet"][:450],
            }
            f.write(json.dumps(compact, ensure_ascii=False) + "\n")

print(f"Total v2 candidates: {len(all_cands)} | Kept for semantic review: {len(kept)} | Dropped mechanically: {len(dropped)}")
print("Kept by tier:", Counter(c["tier"] for c in kept))
print("Drop reasons:", drop_counts.most_common())
print(f"Wrote {n_batches} batches of <= {BATCH_SIZE} contracts to {BATCH_DIR} in {time.time()-t0:.1f}s")
