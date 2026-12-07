// Construit le jeu de données ouvert d'Agent IA Pro à partir du dépôt du site (lecture seule).
import { readFileSync, readdirSync, writeFileSync, mkdirSync } from 'node:fs';
import { join } from 'node:path';
import { pathToFileURL } from 'node:url';
const SITE = process.argv[2] || 'C:/Dev/agent-ia-pro';
const { CAS } = await import(pathToFileURL(join(SITE, 'src/lib/diagnostic.ts')).href);
const NIV = { 1: 'simple', 2: 'intermédiaire', 3: 'complexe' };
const TACHES = { repondre: 'répondre aux mêmes questions', documents: 'lire et traiter des documents', saisie: 'saisir ou ressaisir des données', qualification: 'trier les demandes entrantes', relances: 'relancer', redaction: 'rédiger', recherche: 'chercher une information interne', rapports: 'préparer des rapports et synthèses', planification: 'planifier et coordonner' };
const OUTILS = { m365: 'Microsoft 365', google: 'Google Workspace', crm: 'CRM', erp: 'ERP ou logiciel de gestion', ticketing: 'outil de support', metier: 'logiciel métier' };
const SRC_BPI = "Les audacieux de l'IA, Bpifrance Conseil et Siparex, avril 2026";
const cas = CAS.map((c) => ({
  id: c.id, cas_usage: c.titre, description: c.quoi,
  fonction_principale: c.fonctions[0], fonctions: c.fonctions.join('|'),
  taches: c.taches.map((t) => TACHES[t] || t).join('|'),
  outils_concernes: (c.outils || []).map((o) => OUTILS[o] || o).join('|'),
  complexite: NIV[c.c], indicateurs_de_mesure: c.mesure,
  cout_projet_min_eur_ht: c.cout ? c.cout[0] : '', cout_projet_max_eur_ht: c.cout ? (c.cout[1] ?? '') : '',
  duree_projet: c.duree || '', source_cout_duree: c.cout ? SRC_BPI : '',
  article: c.lire ? `https://agent-ia.pro/${c.lire}` : '',
}));
const sources = [];
for (const f of readdirSync(join(SITE, 'src/content/articles')).filter((f) => f.endsWith('.md'))) {
  const t = readFileSync(join(SITE, 'src/content/articles', f), 'utf8');
  const slug = (t.match(/^slug:\s*"([^"]+)"/m) || [])[1] || f.replace(/\.md$/, '');
  const titre = (t.match(/^title:\s*"([^"]+)"/m) || [])[1] || '';
  for (const m of t.matchAll(/-\s*\{\s*titre:\s*"((?:[^"\\]|\\.)*)"(?:,\s*editeur:\s*"((?:[^"\\]|\\.)*)")?(?:,\s*date:\s*"([^"]*)")?,\s*url:\s*"([^"]+)"\s*\}/g))
    if (!/agent-ia\.pro|dac\.consulting/.test(m[4])) sources.push({ source: m[1], editeur: m[2] || '', date: m[3] || '', url: m[4], cite_par: `https://agent-ia.pro/${slug}`, article: titre });
}
const csv = (rows) => { const k = Object.keys(rows[0]); const q = (v) => { v = String(v ?? ''); return /[",\n;]/.test(v) ? '"' + v.replace(/"/g, '""') + '"' : v; }; return [k.join(','), ...rows.map((r) => k.map((x) => q(r[x])).join(','))].join('\n') + '\n'; };
mkdirSync('data', { recursive: true });
writeFileSync('data/cas_usage_agents_ia.csv', csv(cas)); writeFileSync('data/cas_usage_agents_ia.json', JSON.stringify(cas, null, 2));
writeFileSync('data/sources_publiques_agents_ia.csv', csv(sources)); writeFileSync('data/sources_publiques_agents_ia.json', JSON.stringify(sources, null, 2));
console.log(cas.length, 'cas ;', sources.length, 'sources ;', new Set(sources.map((s) => s.url)).size, 'adresses distinctes');
