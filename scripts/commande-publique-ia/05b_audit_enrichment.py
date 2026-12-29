"""
05b_audit_enrichment.py
Audit de qualite apres enrichissement SIRENE (05_enrich_sirene.py) :
- Verification 0 nom personnel EI en clair (RGPD)
- Regions manquantes
- Top 40 acheteurs et leur famille
- Top 60 prestataires (par montant partage) et leur famille + categorie entreprise
- Tous les prestataires classes 'autre_non_identifie' >= 100k EUR
- Tous les contrats sans nom d'acheteur ou sans titulaire
"""
import json, os
from collections import Counter, defaultdict

TRAVAIL = r"C:\Dev\_donnees\commande-publique-ia\travail"
with open(os.path.join(TRAVAIL, "decp_enriched.json"), encoding="utf-8") as f:
    data = json.load(f)

print(f"Total enriched contracts: {len(data)}")

# 1. Missing buyer names or regions
no_buyer = [c for c in data if not (c["acheteur"].get("nom") or "").strip()]
no_reg = [c for c in data if not (c["acheteur"].get("region_nom") or "").strip()]
print(f"\nMissing buyer name: {len(no_buyer)} | Missing region: {len(no_reg)}")
for c in no_buyer:
    print(f"  NO_BUYER: id={c['id']} aid={c['acheteur'].get('id')} m={c['montant_consolide']:,.0f} obj={c['objet'][:70]}")
for c in no_reg[:25]:
    print(f"  NO_REG: id={c['id']} aid={c['acheteur'].get('id')} nom={c['acheteur'].get('nom')[:30]} dep={c['acheteur'].get('departement_code')} m={c['montant_consolide']:,.0f}")

# 2. RGPD EI check
ei_list = []
for c in data:
    for t in c.get("titulaires", []):
        if t.get("est_ei"):
            ei_list.append((t.get("nom"), t.get("nom_public"), t.get("id_public")))
print(f"\nRGPD EI masked entries: {len(ei_list)}")
bad_ei = [x for x in ei_list if x[1] != "Prestataire indépendant (EI)" or x[2] != ""]
print(f"  RGPD leaks: {len(bad_ei)}")

# 3. Buyer families totals
bf_c = defaultdict(lambda: [0, 0.0])
bf_e = defaultdict(lambda: [0, 0.0])
for c in data:
    f_b = c["acheteur"]["famille"]
    bf_e[f_b][0] += 1; bf_e[f_b][1] += c["montant_consolide"]
    if c["final"]["verdict"] == "IA_COEUR":
        bf_c[f_b][0] += 1; bf_c[f_b][1] += c["montant_consolide"]
print("\n=== BUYER FAMILIES (COEUR / ELARGI) ===")
for k, (n, m) in sorted(bf_e.items(), key=lambda x: x[1][1], reverse=True):
    nc, mc = bf_c[k]
    print(f"  {k:24s} | Coeur: {nc:3d} ({mc/1e6:7.2f} M) | Elargi: {n:3d} ({m/1e6:7.2f} M)")

# 4. Top 30 buyers (Elargi)
by_buyer = defaultdict(lambda: [0, 0.0, "", ""])
for c in data:
    key = c["acheteur"]["nom"] or c["acheteur"]["id"]
    by_buyer[key][0] += 1
    by_buyer[key][1] += c["montant_consolide"]
    by_buyer[key][2] = c["acheteur"]["famille"]
    by_buyer[key][3] = c["acheteur"]["region_nom"]
print("\n=== TOP 30 BUYERS (ELARGI) ===")
for i, (k, (n, m, fam, reg)) in enumerate(sorted(by_buyer.items(), key=lambda x: x[1][1], reverse=True)[:30], 1):
    print(f"  {i:2d}. {m/1e6:7.2f}M ({n:2d}) | {fam:21s} | {reg[:18]:18s} | {k[:55]}")

# 5. Supplier families (equal split)
sf_c = defaultdict(float)
sf_e = defaultdict(float)
by_sup = defaultdict(lambda: [0, 0.0, "", "", ""])
for c in data:
    tits = c.get("titulaires") or []
    if not tits:
        sf_e["autre_non_identifie"] += c["montant_consolide"]
        if c["final"]["verdict"] == "IA_COEUR":
            sf_c["autre_non_identifie"] += c["montant_consolide"]
        continue
    share = c["montant_consolide"] / len(tits)
    for t in tits:
        fam = t.get("famille", "autre_non_identifie")
        sf_e[fam] += share
        if c["final"]["verdict"] == "IA_COEUR":
            sf_c[fam] += share
        sk = t.get("nom_public") or "?"
        by_sup[sk][0] += 1
        by_sup[sk][1] += share
        by_sup[sk][2] = fam
        by_sup[sk][3] = t.get("sirene_cat") or ""
        by_sup[sk][4] = t.get("sirene_naf") or ""

print("\n=== SUPPLIER ECOSYSTEM FAMILIES (EQUAL SPLIT) ===")
tot_c = sum(sf_c.values())
tot_e = sum(sf_e.values())
for k, m in sorted(sf_e.items(), key=lambda x: x[1], reverse=True):
    mc = sf_c[k]
    print(f"  {k:22s} | Coeur: {mc/1e6:7.2f}M ({100*mc/tot_c:5.1f}%) | Elargi: {m/1e6:7.2f}M ({100*m/tot_e:5.1f}%)")

print("\n=== TOP 55 SUPPLIERS (EQUAL SPLIT, ELARGI) ===")
for i, (k, (n, m, fam, cat, naf)) in enumerate(sorted(by_sup.items(), key=lambda x: x[1][1], reverse=True)[:55], 1):
    print(f"  {i:2d}. {m/1e6:7.2f}M ({n:2d}) | {fam:20s} | cat={cat:3s} | naf={naf:6s} | {k[:45]}")

print("\n=== SUPPLIERS IN 'autre_non_identifie' >= 100k EUR ===")
for k, (n, m, fam, cat, naf) in sorted(by_sup.items(), key=lambda x: x[1][1], reverse=True):
    if fam == "autre_non_identifie" and m >= 100_000:
        print(f"  {m/1e6:7.2f}M ({n:2d}) | cat={cat:3s} | naf={naf:6s} | {k[:55]}")
