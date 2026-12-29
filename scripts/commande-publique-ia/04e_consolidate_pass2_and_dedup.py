"""
04e_consolidate_pass2_and_dedup.py
Consolide Passe 1 + Passe 2 (double controle independant), calcule les metriques d'accord,
purge les referencements SAD <= 1 EUR (0 EUR, 0.10 EUR, 0.20 EUR, 1 EUR),
deduplique les plafonds multi-attributaires repetes (meme jour ou a <= 60 jours),
les doublons techniques et republications inter-annees, les republications centrales
d'achat (CANUT Lots 1 a 4) et les marches subsequents deja inclus dans un accord-cadre parent.
"""
import json, os, re, glob, html
from datetime import datetime
from collections import Counter, defaultdict

TRAVAIL = r"C:\Dev\_donnees\commande-publique-ia\travail"
P2_DIR = os.path.join(TRAVAIL, "pass2")

with open(os.path.join(TRAVAIL, "decp_pass1_merged.json"), encoding="utf-8") as f:
    merged = json.load(f)

p2_files = sorted(glob.glob(os.path.join(P2_DIR, "audit_*_p2.json")))
if len(p2_files) < 7:
    raise FileNotFoundError(f"Expected 7 pass2 files, found {len(p2_files)}: {p2_files}")

p2_map = {}
for fp in p2_files:
    with open(fp, encoding="utf-8") as f:
        for row in json.load(f):
            p2_map[row["uid"]] = row

print(f"Loaded {len(merged)} Pass 1 records and {len(p2_map)} Pass 2 audited records.")

# Compute inter-pass agreement metrics
agree_verdict = 0
agree_cas = 0
agree_agent = 0
agree_all = 0
transitions = Counter()
disagreements = []

final_records = []
for r in merged:
    uid = r["uid"]
    p1 = r["p1"]
    p2 = p2_map.get(uid)
    if p2:
        v_same = (p1["verdict"] == p2["verdict"])
        c_same = (p1["cas_usage"] == p2["cas_usage"])
        a_same = (bool(p1["is_agent_ia"]) == bool(p2["is_agent_ia"]))
        agree_verdict += int(v_same)
        agree_cas += int(c_same)
        agree_agent += int(a_same)
        agree_all += int(v_same and c_same and a_same)
        if not v_same:
            transitions[f"{p1['verdict']} -> {p2['verdict']}"] += 1
        if not (v_same and c_same and a_same):
            disagreements.append({
                "uid": uid, "id": r["id"], "yr": r["annee"],
                "m": round(r["montant_rationalise"] or 0),
                "ach": r["acheteur"]["nom"], "obj": r["objet"][:140],
                "p1": p1, "p2": p2,
            })
        fin = {
            "verdict": p2["verdict"],
            "is_agent_ia": bool(p2["is_agent_ia"]),
            "cas_usage": p2["cas_usage"],
            "audited_p2": True,
            "p2_changed": bool(p2.get("changed")),
            "p2_note": p2.get("note", ""),
        }
    else:
        fin = {
            "verdict": p1["verdict"],
            "is_agent_ia": bool(p1["is_agent_ia"]) if p1["cas_usage"] != "formation_conseil_gouvernance" else False,
            "cas_usage": p1["cas_usage"],
            "audited_p2": False,
            "p2_changed": False,
            "p2_note": "",
        }
    if fin["verdict"] == "HORS_SUJET":
        fin["is_agent_ia"] = False
        fin["cas_usage"] = "hors_sujet"
    rec = dict(r)
    # Clean HTML entities in objet (e.g. &#8217;)
    rec["objet"] = html.unescape(rec.get("objet") or "")
    rec["final"] = fin
    final_records.append(rec)

n_p2 = len(p2_map)
# Also compute agreement excluding FTV 0 EUR SAD lines (which were batch-reclassified in P2)
non_sad_p2 = [r for r in final_records if r["final"]["audited_p2"] and (r["montant_rationalise"] or 0) > 1.0]
ns_agree_v = sum(1 for r in non_sad_p2 if r["p1"]["verdict"] == r["final"]["verdict"])
ns_agree_c = sum(1 for r in non_sad_p2 if r["p1"]["cas_usage"] == r["final"]["cas_usage"])
ns_agree_a = sum(1 for r in non_sad_p2 if bool(r["p1"]["is_agent_ia"]) == bool(r["final"]["is_agent_ia"]))

audit_metrics = {
    "candidats_bruts_v2": 2889,
    "ecartes_mecaniques": 1223,
    "repeches_audit_ecartes": 5,
    "revus_passe1": len(merged),
    "audites_passe2": n_p2,
    "audites_passe2_prix_sup_1_eur": len(non_sad_p2),
    "accord_verdict_pct": round(100 * agree_verdict / n_p2, 1),
    "accord_verdict_prix_pct": round(100 * ns_agree_v / len(non_sad_p2), 1),
    "accord_cas_usage_pct": round(100 * agree_cas / n_p2, 1),
    "accord_agent_ia_pct": round(100 * agree_agent / n_p2, 1),
    "accord_total_pct": round(100 * agree_all / n_p2, 1),
    "transitions_verdict": dict(transitions),
    "verdicts_finaux_bruts": dict(Counter(r["final"]["verdict"] for r in final_records)),
    "montant_retire_passe2_hors_sujet_eur": round(sum(
        (r["montant_rationalise"] or 0) for r in final_records
        if r["final"]["audited_p2"] and r["p1"]["verdict"] in ("IA_COEUR", "IA_MIXTE") and r["final"]["verdict"] == "HORS_SUJET"
    )),
}
print("\n=== INTER-PASS AUDIT METRICS ===")
print(json.dumps(audit_metrics, ensure_ascii=False, indent=2))

with open(os.path.join(TRAVAIL, "audit_disagreements.json"), "w", encoding="utf-8") as f:
    json.dump(disagreements, f, ensure_ascii=False, indent=2)

# Keep only IA_COEUR and IA_MIXTE
retained = [r for r in final_records if r["final"]["verdict"] in ("IA_COEUR", "IA_MIXTE")]

# Rule S0: Exclude symbolic/zero-euro SAD catalog admissions (<= 1.00 EUR: 0 EUR, 0.10 EUR, 0.20 EUR, 1.00 EUR)
sad_zero = [r for r in retained if (r["montant_rationalise"] or 0) <= 1.0]
priced = [r for r in retained if (r["montant_rationalise"] or 0) > 1.0]
audit_metrics["retenus_bruts_ia"] = len(retained)
audit_metrics["referencements_symboliques_exclus"] = len(sad_zero)
audit_metrics["retenus_avec_montant_avant_dedup"] = len(priced)
print(f"\nRetained IA_COEUR+IA_MIXTE: {len(retained)} | Priced (>1 EUR): {len(priced)} | Symbolic/0-1 EUR SAD excluded: {len(sad_zero)}")

def norm_obj(s):
    s = (s or "").lower().strip()
    s = re.sub(r"['’`´]", " ", s)
    s = re.sub(r"[^a-z0-9àâäéèêëïîôùûüç]+", " ", s)
    return re.sub(r"\s+", " ", s).strip()

def parse_dt(d):
    try:
        return datetime.strptime((d or "")[:10], "%Y-%m-%d")
    except Exception:
        return None

def tits_siren_key(r):
    return tuple(sorted(re.sub(r"\D", "", t.get("id") or "")[:9] for t in r.get("titulaires", []) if t.get("id")))

dedup_log = []

# Rule D2: Cross-buyer central purchasing republication (CANUT Lot 1 republished by CNFPT & PACA)
cross_groups = defaultdict(list)
for r in priced:
    tk = tits_siren_key(r)
    if tk and (r["montant_rationalise"] or 0) >= 500_000:
        cross_groups[(r["dateNotification"], round(r["montant_rationalise"]), tk)].append(r)

cross_drop_uids = set()
for k, grp in cross_groups.items():
    buyers = set(x["acheteur"]["id"] for x in grp)
    if len(buyers) > 1:
        centrales = [x for x in grp if (x["acheteur"]["id"] or "")[:9] in ("924435951", "130005010", "776056467")]
        if centrales:
            keeper = centrales[0]
            for x in grp:
                if x["uid"] != keeper["uid"]:
                    cross_drop_uids.add(x["uid"])
                    dedup_log.append({
                        "rule": "D2_cross_buyer_centrale_repub",
                        "kept_uid": keeper["uid"], "dropped_uid": x["uid"],
                        "montant_evite": round(x["montant_rationalise"] or 0),
                        "detail": f"{x['acheteur']['nom']} republie le plafond de {keeper['acheteur']['nom']} ({k[0]})"
                    })

priced = [r for r in priced if r["uid"] not in cross_drop_uids]

# Rule D1a: Same buyer + same date + same montant + same titulaires (technical duplicate, unless distinct Lot numbers)
same_tit_groups = defaultdict(list)
for r in priced:
    tk = tits_siren_key(r)
    if tk:
        same_tit_groups[(r["acheteur"]["id"], r["dateNotification"], round(r["montant_rationalise"]), tk, r["final"]["verdict"])].append(r)

tech_drop_uids = set()
for k, grp in same_tit_groups.items():
    if len(grp) > 1:
        lots = set()
        for x in grp:
            lm = re.findall(r"(?:lot\s*(?:n°\s*)?\d+|#\d+|cat[ée]gorie\s*(?:n°\s*)?\d+)", (x["objet"] or "").lower())
            lots.add(tuple(lm))
        if len(lots) == len(grp) and any(lots):
            continue
        grp_sorted = sorted(grp, key=lambda x: len(x["objet"] or ""), reverse=True)
        keeper = grp_sorted[0]
        for x in grp_sorted[1:]:
            tech_drop_uids.add(x["uid"])
            dedup_log.append({
                "rule": "D1a_doublon_technique_meme_titulaire",
                "kept_uid": keeper["uid"], "dropped_uid": x["uid"],
                "montant_evite": round(x["montant_rationalise"] or 0),
                "detail": f"{keeper['acheteur']['nom']} | {keeper['dateNotification']} | {keeper['objet'][:75]}"
            })

priced = [r for r in priced if r["uid"] not in tech_drop_uids]

# Rule D1e: Cross-date exact republication / amendment duplicating ceiling
# Same buyer + same titulaires + same montant + same normalized objet (e.g. PACA Open Emploi 2022/23/24, CCAS Kokoon IA 2023/25)
repub_groups = defaultdict(list)
for r in priced:
    tk = tits_siren_key(r)
    if tk:
        repub_groups[(r["acheteur"]["id"], tk, round(r["montant_rationalise"]), norm_obj(r["objet"]))].append(r)

repub_drop_uids = set()
for k, grp in repub_groups.items():
    if len(grp) > 1:
        # Check if IDs share a root prefix (like 2022220079 / 202222007900 / 202222007901 or 2023300124 / 202330012401)
        # Do NOT merge genuine annual renewals with totally different contract IDs (like ASP Dataiku 2632259 in 2024 vs 2862777 in 2025)
        ids_clean = [re.sub(r"[^A-Za-z0-9]", "", x["id"] or "") for x in grp]
        share_prefix = any(
            ids_clean[i] and ids_clean[j] and (ids_clean[i].startswith(ids_clean[j]) or ids_clean[j].startswith(ids_clean[i]) or ids_clean[i][:8] == ids_clean[j][:8])
            for i in range(len(ids_clean)) for j in range(i + 1, len(ids_clean))
        )
        if share_prefix:
            # Keep earliest notification date (original award)
            grp_sorted = sorted(grp, key=lambda x: x["dateNotification"])
            keeper = grp_sorted[0]
            for x in grp_sorted[1:]:
                repub_drop_uids.add(x["uid"])
                dedup_log.append({
                    "rule": "D1e_republication_avenant_meme_marche",
                    "kept_uid": keeper["uid"], "dropped_uid": x["uid"],
                    "montant_evite": round(x["montant_rationalise"] or 0),
                    "detail": f"{keeper['acheteur']['nom']} | {keeper['id']} ({keeper['dateNotification']}) republie en {x['id']} ({x['dateNotification']})"
                })

priced = [r for r in priced if r["uid"] not in repub_drop_uids]

# Rule D1b / D1c / D1d: Multi-attributaire clusters
# Same buyer + same FULL normalized objet + same montant, notified within <= 60 days (catches both same-day and staggered awards like Proparco Lot 1 & DEPAFI VSA)
ma_buckets = defaultdict(list)
for r in priced:
    ma_buckets[(r["acheteur"]["id"], norm_obj(r["objet"]), round(r["montant_rationalise"]))].append(r)

consolidated = []
for bkey, items in ma_buckets.items():
    # Split into date clusters where consecutive notifications are <= 60 days apart
    items_sorted = sorted(items, key=lambda x: x["dateNotification"] or "")
    clusters = []
    for it in items_sorted:
        dt = parse_dt(it["dateNotification"])
        if not clusters:
            clusters.append([it])
        else:
            prev_dt = parse_dt(clusters[-1][-1]["dateNotification"])
            if dt and prev_dt and abs((dt - prev_dt).days) <= 60:
                clusters[-1].append(it)
            else:
                clusters.append([it])

    for grp in clusters:
        if len(grp) == 1:
            rec = dict(grp[0])
            rec["montant_consolide"] = float(rec["montant_rationalise"])
            rec["n_lignes_decp"] = 1
            rec["dedup_note"] = ""
            consolidated.append(rec)
        else:
            m = bkey[2]
            k = len(grp)
            prod = m * k
            near_round_100k = abs(prod - round(prod / 100_000) * 100_000) <= max(20, k * 2)
            already_divided = (m % 1000 != 0) and near_round_100k and (prod >= 100_000)

            merged_tits = []
            seen_t = set()
            for x in grp:
                for t in x.get("titulaires", []):
                    tk = (re.sub(r"\D", "", t.get("id") or "")[:9], t.get("nom") or "")
                    if tk not in seen_t:
                        seen_t.add(tk)
                        merged_tits.append(t)

            rec = dict(grp[0])
            rec["titulaires"] = merged_tits
            rec["n_lignes_decp"] = k
            rec["uids_regroupes"] = [x["uid"] for x in grp]
            if already_divided:
                total_m = round(prod / 100_000) * 100_000 if abs(prod - round(prod / 100_000) * 100_000) <= k * 2 else prod
                rec["montant_consolide"] = float(total_m)
                rec["dedup_note"] = f"multi_attributaire_divise_{k}x{m}={total_m}"
                dedup_log.append({
                    "rule": "D1b_multi_attributaire_deja_divise_regroupe",
                    "kept_uid": rec["uid"], "n_rows": k, "montant_evite": 0,
                    "montant_consolide": total_m,
                    "detail": f"{rec['acheteur']['nom']} | {k} titulaires x {m:,} = {total_m:,} EUR | {rec['objet'][:65]}"
                })
            else:
                rec["montant_consolide"] = float(m)
                rec["dedup_note"] = f"multi_attributaire_plafond_partage_{k}x{m}_ramene_a_{m}"
                dedup_log.append({
                    "rule": "D1c_multi_attributaire_plafond_repete",
                    "kept_uid": rec["uid"], "n_rows": k,
                    "montant_evite": m * (k - 1),
                    "montant_consolide": m,
                    "detail": f"{rec['acheteur']['nom']} | {k} titulaires x {m:,} ramene au plafond partage {m:,} EUR | {rec['objet'][:65]}"
                })
            consolidated.append(rec)

# Rule D2b: CANUT 2024-09-27 Lots 2, 3, 4 published under CNFPT SIRET (verified via canut.org)
# Re-tag them cleanly as CANUT central purchasing lots AND net Nice / Metropole Nice / Paris Lot 2 adherences from the 40M Lot 2 parent!
CANUT_CNFPT_LOTS = {
    "202662077": ("CANUT (publié via CNFPT) - Lot 2 Audits et conseil stratégique IA", "lot2"),
    "202662078": ("CANUT (publié via CNFPT) - Lot 3 Conformité juridique IA", "lot3"),
    "20251450003204": ("CANUT (publié via CNFPT) - Lot 4 Cybersécurité IA", "lot4"),
}
canut_lot2_parent = None
canut_lot2_subs = []
for r in consolidated:
    if r["id"] in CANUT_CNFPT_LOTS and (r["acheteur"]["id"] or "").startswith("180014045"):
        label, lot_code = CANUT_CNFPT_LOTS[r["id"]]
        r["acheteur"]["centrale_reattribuee"] = label
        r["acheteur"]["nom_original_decp"] = r["acheteur"]["nom"]
        r["acheteur"]["nom"] = label
        if lot_code == "lot2":
            canut_lot2_parent = r
    elif r["id"] in ("202425V0616-02", "202425N0228-02", "2025S046890000"):
        canut_lot2_subs.append(r)

if canut_lot2_parent and canut_lot2_subs:
    sum_subs = sum(s["montant_consolide"] for s in canut_lot2_subs)
    orig = canut_lot2_parent["montant_consolide"]
    residual = max(0.0, orig - sum_subs)
    canut_lot2_parent["montant_brut_avant_subsequents"] = orig
    canut_lot2_parent["montant_consolide"] = residual
    canut_lot2_parent["dedup_note"] = f"plafond_canut_lot2_net_de_{len(canut_lot2_subs)}_adhesions"
    dedup_log.append({
        "rule": "D2b_canut_lot2_net_des_adhesions",
        "kept_uid": canut_lot2_parent["uid"],
        "n_subsequents": len(canut_lot2_subs),
        "montant_evite": round(min(orig, sum_subs)),
        "detail": f"CANUT Lot 2 (40 M EUR) net des adhesions Nice (16 M), Metropole Nice (4 M) et Ville de Paris (0.8 M) -> reliquat {residual:,.0f} EUR"
    })
    print(f"\nRule D2b CANUT Lot 2: parent {orig:,.0f} - {len(canut_lot2_subs)} adhesions ({sum_subs:,.0f}) = residual {residual:,.0f} EUR")

# Rule D3: Generic parent Accord-cadre vs Marches subsequents (ACIM 202508775S + ALL idAccordCadre parent links!)
# 3a: ACIM 202508775S
acim_parent = None
acim_subs = []
for r in consolidated:
    if r["id"] == "2697934" and (r["acheteur"]["id"] or "") == "13001540700013":
        acim_parent = r
    elif r.get("idAccordCadre") == "202508775S":
        acim_subs.append(r)

if acim_parent and acim_subs:
    sum_subs = sum(s["montant_consolide"] for s in acim_subs)
    orig = acim_parent["montant_consolide"]
    residual = max(0.0, orig - sum_subs)
    acim_parent["montant_brut_avant_subsequents"] = orig
    acim_parent["montant_consolide"] = residual
    acim_parent["dedup_note"] = f"plafond_parent_acim_net_de_{len(acim_subs)}_subsequents"
    dedup_log.append({
        "rule": "D3_parent_acim_net_des_subsequents",
        "kept_uid": acim_parent["uid"],
        "n_subsequents": len(acim_subs),
        "montant_evite": round(min(orig, sum_subs)),
        "detail": f"ACIM 202508775S parent {orig:,.0f} EUR net de {len(acim_subs)} marches subsequents ministeriels ({sum_subs:,.0f} EUR) -> reliquat {residual:,.0f} EUR"
    })
    print(f"Rule D3a ACIM 202508775S: parent {orig:,.0f} - {len(acim_subs)} subs ({sum_subs:,.0f}) = residual {residual:,.0f} EUR")

# 3b: Generic idAccordCadre matching another consolidated contract id (same buyer)
by_buyer_id = {(r["acheteur"]["id"], r["id"]): r for r in consolidated if r.get("id")}
parent_subs_map = defaultdict(list)
same_day_dup_drop = set()

for r in consolidated:
    iac = r.get("idAccordCadre")
    if iac and iac != r["id"]:
        par = by_buyer_id.get((r["acheteur"]["id"], iac))
        if par and par["uid"] != r["uid"]:
            # If exact same date and exact same montant (like CNFPT AuRA 2026 -> 202629), it's a duplicate of the parent, not a drawdown!
            if par["dateNotification"] == r["dateNotification"] and round(par["montant_consolide"]) == round(r["montant_consolide"]):
                same_day_dup_drop.add(r["uid"])
                dedup_log.append({
                    "rule": "D3b_doublon_idAccordCadre_meme_jour",
                    "kept_uid": par["uid"], "dropped_uid": r["uid"],
                    "montant_evite": round(r["montant_consolide"]),
                    "detail": f"{r['acheteur']['nom']} | {r['id']} duplique {par['id']} le {r['dateNotification']} ({r['montant_consolide']:,.0f} EUR)"
                })
            else:
                parent_subs_map[par["uid"]].append(r)

if same_day_dup_drop:
    consolidated = [r for r in consolidated if r["uid"] not in same_day_dup_drop]

uid_map = {r["uid"]: r for r in consolidated}
for par_uid, subs in parent_subs_map.items():
    par = uid_map.get(par_uid)
    if not par:
        continue
    sum_subs = sum(s["montant_consolide"] for s in subs)
    orig = par["montant_consolide"]
    residual = max(0.0, orig - sum_subs)
    par["montant_brut_avant_subsequents"] = orig
    par["montant_consolide"] = residual
    par["dedup_note"] = f"plafond_parent_net_de_{len(subs)}_subsequents"
    dedup_log.append({
        "rule": "D3c_parent_accord_cadre_net_des_subsequents",
        "kept_uid": par["uid"],
        "n_subsequents": len(subs),
        "montant_evite": round(min(orig, sum_subs)),
        "detail": f"{par['acheteur']['nom']} | parent {par['id']} ({orig:,.0f} EUR) net de {len(subs)} subsequents ({sum_subs:,.0f} EUR) -> reliquat {residual:,.0f} EUR"
    })
    print(f"Rule D3c {par['acheteur']['nom']} ({par['id']}): parent {orig:,.0f} - {len(subs)} subs ({sum_subs:,.0f}) = residual {residual:,.0f} EUR")

# Save consolidated verified file + dedup_log + audit_metrics
total_evite = sum(d.get("montant_evite", 0) for d in dedup_log)
audit_metrics["marches_consolides_finaux"] = len(consolidated)
audit_metrics["montant_evite_dedup_eur"] = round(total_evite)
audit_metrics["nb_ajustements_dedup"] = len(dedup_log)

coeur = [r for r in consolidated if r["final"]["verdict"] == "IA_COEUR"]
mixte = [r for r in consolidated if r["final"]["verdict"] == "IA_MIXTE"]
agents = [r for r in consolidated if r["final"]["is_agent_ia"]]

print(f"\n=== FINAL CONSOLIDATED SUMMARY (BEFORE SIRENE ENRICHMENT) ===")
print(f"  Total consolidated contracts (>1 EUR): {len(consolidated)}")
print(f"  IA_COEUR : {len(coeur):4d} marches | {sum(r['montant_consolide'] for r in coeur)/1e6:8.2f} M EUR")
print(f"  IA_MIXTE : {len(mixte):4d} marches | {sum(r['montant_consolide'] for r in mixte)/1e6:8.2f} M EUR")
print(f"  TOTAL    : {len(consolidated):4d} marches | {sum(r['montant_consolide'] for r in consolidated)/1e6:8.2f} M EUR")
print(f"  DONT AGENTS IA & GENAI (is_agent_ia=True): {len(agents):4d} marches | {sum(r['montant_consolide'] for r in agents)/1e6:8.2f} M EUR")
print(f"  Phantom double-counting purged by D1/D2/D3: {total_evite/1e6:,.2f} M EUR ({len(dedup_log)} adjustments)")

with open(os.path.join(TRAVAIL, "decp_verified_double_control.json"), "w", encoding="utf-8") as f:
    json.dump(consolidated, f, ensure_ascii=False)
with open(os.path.join(TRAVAIL, "dedup_log.json"), "w", encoding="utf-8") as f:
    json.dump(dedup_log, f, ensure_ascii=False, indent=2)
with open(os.path.join(TRAVAIL, "audit_metrics.json"), "w", encoding="utf-8") as f:
    json.dump(audit_metrics, f, ensure_ascii=False, indent=2)
