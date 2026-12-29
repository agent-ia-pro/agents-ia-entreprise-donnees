"""
03d_clean_boamp.py
Filtre proprement les 821 avis BOAMP (2020-2026) pour eliminer les faux positifs
(DIA diagnostic/supermarche, GBM IA interarmees, OP IA 2059, etc.) et extrait les montants
et les stats annuelles propres (appels d'offres vs attributions).
"""
import json, re
from collections import Counter

with open(r"C:\Dev\_donnees\commande-publique-ia\travail\boamp_clean_raw.json", encoding="utf-8") as f:
    raw = json.load(f)

EXPLICIT_IA_RE = re.compile(
    r"(intelligence[s]? artificielle[s]?|ia générative|ia generative|\bgenai\b|agentique|agent[s]? ia\b|agent[s]? d['’]ia"
    r"|chatbot|callbot|voicebot|agent[s]? conversationnel[s]?|assistant[s]? conversationnel[s]?|assistant[s]? virtuel[s]?|robot[s]? conversationnel[s]?"
    r"|machine learning|deep learning|apprentissage automatique|apprentissage profond|modèle[s]? de langage|modele[s]? de langage"
    r"|chatgpt|mistral ai|dataiku|palantir|data science|vidéoprotection algorithmique|videoprotection algorithmique|vidéosurveillance algorithmique"
    r"|reconnaissance vocale|transcription automatique|conformité d['’]ia|plateforme[s]? d['’]ia|par ia\b|de l['’]ia\b|à l['’]ia\b|a l['’]ia\b|sur l['’]ia\b|d['’]ia\b|l['’]ia\b)",
    re.I
)

FP_BOAMP_RE = re.compile(
    r"(supermarche dia|supermarché dia|dossiers individuels des agents|gbm ia|interarmées|interarmees|gants de combat"
    r"|op ia \d|etude.*dia.*avp|étude.*dia.*avp|moe \(dia|dia/esq|ia800|ia900|véhicule sans aménagement)",
    re.I
)

kept = []
dropped = []
for r in raw["records"]:
    obj = r.get("objet") or ""
    don = r.get("donnees_excerpt") or ""
    q = r.get("matched_queries", [])
    if FP_BOAMP_RE.search(obj):
        dropped.append((r["idweb"], "fp_pattern", obj[:80]))
        continue
    # If matched ia_objet, bot_objet, ml_llm_objet -> almost 100% genuine AI (check Copilote ERP)
    if any(x in q for x in ("ia_objet", "bot_objet", "ml_llm_objet")):
        if "copilote" in obj.lower() and not EXPLICIT_IA_RE.search(obj):
            dropped.append((r["idweb"], "copilote_erp", obj[:80]))
            continue
        r["boamp_scope"] = "objet_explicite"
        kept.append(r)
        continue
    # If matched ia_donnees (literally contains "intelligence artificielle" in donnees JSON)
    if "ia_donnees" in q:
        r["boamp_scope"] = "objet_explicite" if EXPLICIT_IA_RE.search(obj) else "corps_avis_ia"
        kept.append(r)
        continue
    # If matched ONLY iag_agent_objet -> must pass EXPLICIT_IA_RE on objet!
    if EXPLICIT_IA_RE.search(obj):
        r["boamp_scope"] = "objet_explicite"
        kept.append(r)
    else:
        dropped.append((r["idweb"], "no_explicit_ia_in_objet", obj[:80]))

# Deduplicate repeated/republished BOAMP notices for the same consultation (by contractfolderid or objet+acheteur+year+nature)
# Keep BOTH raw notices AND deduplicated consultations!
out = {
    "total_raw": len(raw["records"]),
    "total_kept": len(kept),
    "total_dropped": len(dropped),
    "records": kept,
}
with open(r"C:\Dev\_donnees\commande-publique-ia\travail\boamp_verified.json", "w", encoding="utf-8") as f:
    json.dump(out, f, ensure_ascii=False)

print(f"BOAMP kept: {len(kept)} | dropped: {len(dropped)}")
print("\n=== BOAMP KEPT BY YEAR AND NATURE (APPEL_OFFRE / ATTRIBUTION) ===")
by_y = {}
for r in kept:
    y = (r.get("dateparution") or "")[:4]
    n = r.get("nature") or "AUTRE"
    by_y.setdefault(y, Counter())[n] += 1
for y in sorted(by_y):
    c = by_y[y]
    print(f"  {y}: AO={c['APPEL_OFFRE']:3d} | ATTR={c['ATTRIBUTION']:3d} | RECT={c['RECTIFICATIF']:2d} | TOTAL={sum(c.values()):3d}")

# Also count unique consultations (deduplicated by contractfolderid if present, else (nomacheteur, objet[:60], year))
print("\n=== BOAMP UNIQUE CONSULTATIONS (APPELS D'OFFRES DEDUPLIQUES PAR DOSSIER) ===")
for y in sorted(by_y):
    aos = [r for r in kept if (r.get("dateparution") or "")[:4] == y and r.get("nature") == "APPEL_OFFRE"]
    keys = set()
    for r in aos:
        cf = (r.get("contractfolderid") or "").strip()
        k = (r.get("nomacheteur") or "", cf if cf else (r.get("objet") or "").lower()[:60])
        keys.add(k)
    attrs = [r for r in kept if (r.get("dateparution") or "")[:4] == y and r.get("nature") == "ATTRIBUTION"]
    print(f"  {y}: AO_avis={len(aos):3d} (consultations_uniques={len(keys):3d}) | ATTR_avis={len(attrs):3d}")

print("\nSample dropped (first 15):")
for d in dropped[:15]:
    print(" ", d)
