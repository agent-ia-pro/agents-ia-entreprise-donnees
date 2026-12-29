"""
03b_fetch_boamp_clean.py
Interroge proprement l'API BOAMP v2.1 (DILA, Licence Ouverte v2.0) avec expressions exactes (sans bruit 'agent')
pour couvrir integralement 2020-2026 (appels d'offres et attributions).
"""
import urllib.request, urllib.parse, json, gzip, os, time
from collections import Counter

OUT_DIR = r"C:\Dev\_donnees\commande-publique-ia\travail"
BASE = "https://boamp-datadila.opendatasoft.com/api/explore/v2.1/catalog/datasets/boamp/records"

QUERIES = [
    ("ia_objet", 'objet LIKE "%intelligence artificielle%" AND dateparution>="2020-01-01" AND dateparution<="2026-12-31"'),
    ("ia_donnees", 'search(donnees, "\\"intelligence artificielle\\"") AND dateparution>="2020-01-01" AND dateparution<="2026-12-31"'),
    ("iag_agent_objet", '(objet LIKE "%IA générative%" OR objet LIKE "%IA generative%" OR objet LIKE "%GenAI%" OR objet LIKE "%agentique%" OR objet LIKE "%agent IA%" OR objet LIKE "%agents IA%" OR objet LIKE "%d''IA%" OR objet LIKE "%l''IA%" OR objet LIKE "% IA %") AND dateparution>="2020-01-01" AND dateparution<="2026-12-31"'),
    ("bot_objet", '(objet LIKE "%chatbot%" OR objet LIKE "%callbot%" OR objet LIKE "%voicebot%" OR objet LIKE "%agent conversationnel%" OR objet LIKE "%assistant conversationnel%" OR objet LIKE "%assistant virtuel%" OR objet LIKE "%robot conversationnel%") AND dateparution>="2020-01-01" AND dateparution<="2026-12-31"'),
    ("ml_llm_objet", '(objet LIKE "%machine learning%" OR objet LIKE "%deep learning%" OR objet LIKE "%apprentissage automatique%" OR objet LIKE "%modèle de langage%" OR objet LIKE "%modele de langage%" OR objet LIKE "%ChatGPT%" OR objet LIKE "%Mistral AI%" OR objet LIKE "%Dataiku%" OR objet LIKE "%Palantir%" OR objet LIKE "%data science%" OR objet LIKE "%vidéoprotection algorithmique%" OR objet LIKE "%videoprotection algorithmique%" OR objet LIKE "%reconnaissance vocale%" OR objet LIKE "%transcription automatique%") AND dateparution>="2020-01-01" AND dateparution<="2026-12-31"'),
]

SELECT_FIELDS = "idweb,id,contractfolderid,objet,dateparution,nomacheteur,titulaire,code_departement,type_procedure,procedure_libelle,nature,nature_libelle,nature_categorise,type_marche,descripteur_libelle,annonce_lie,url_avis,donnees"

def fetch_json(url):
    req = urllib.request.Request(url, headers={"User-Agent": "agent-ia-pro-observatoire/1.0", "Accept-Encoding": "gzip"})
    with urllib.request.urlopen(req, timeout=25) as r:
        raw = r.read()
        if raw[:2] == b"\x1f\x8b":
            raw = gzip.decompress(raw)
        return json.loads(raw.decode("utf-8"))

records = {}
stats = {}

for qname, where in QUERIES:
    t0 = time.time()
    offset = 0
    total = None
    fetched = 0
    while True:
        params = urllib.parse.urlencode({
            "select": SELECT_FIELDS,
            "where": where,
            "order_by": "dateparution asc",
            "limit": 100,
            "offset": offset,
        })
        url = f"{BASE}?{params}"
        try:
            data = fetch_json(url)
        except Exception as e:
            print(f"[{qname}] ERROR at offset {offset}: {e}", flush=True)
            break
        if total is None:
            total = data.get("total_count", 0)
            print(f"[{qname}] total_count={total}", flush=True)
        batch = data.get("results", [])
        if not batch:
            break
        for r in batch:
            idweb = r.get("idweb")
            if not idweb:
                continue
            if idweb not in records:
                don_raw = r.get("donnees")
                don_str = don_raw if isinstance(don_raw, str) else json.dumps(don_raw, ensure_ascii=False) if don_raw else ""
                r_clean = {k: r.get(k) for k in [
                    "idweb", "id", "contractfolderid", "objet", "dateparution",
                    "nomacheteur", "titulaire", "code_departement", "type_procedure",
                    "procedure_libelle", "nature", "nature_libelle", "nature_categorise",
                    "type_marche", "descripteur_libelle", "annonce_lie", "url_avis"
                ]}
                r_clean["matched_queries"] = [qname]
                r_clean["donnees_excerpt"] = don_str[:3500]
                records[idweb] = r_clean
            else:
                if qname not in records[idweb]["matched_queries"]:
                    records[idweb]["matched_queries"].append(qname)
        fetched += len(batch)
        offset += 100
        if offset >= total or offset >= 5000:
            break
        time.sleep(0.04)
    stats[qname] = {"total_count": total, "fetched": fetched, "sec": round(time.time() - t0, 1)}
    print(f"  -> done {qname}: {fetched}/{total} in {stats[qname]['sec']}s", flush=True)

out_path = os.path.join(OUT_DIR, "boamp_clean_raw.json")
out_list = list(records.values())
with open(out_path, "w", encoding="utf-8") as f:
    json.dump({"stats": stats, "count": len(out_list), "records": out_list}, f, ensure_ascii=False)

by_yn = Counter(((r.get("dateparution") or "")[:4], r.get("nature")) for r in out_list)
print(f"\nTotal distinct BOAMP clean records: {len(out_list)} ({os.path.getsize(out_path)/1e6:.2f} MB)", flush=True)
for k in sorted(by_yn):
    print(" ", k, by_yn[k], flush=True)
