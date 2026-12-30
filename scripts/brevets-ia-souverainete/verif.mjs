// verif.mjs : Double verification INDEPENDANTE en Node.js (zero code partage avec Python)
// Relit directement les fichiers bruts d'extraction :
//   - travail/epo_apps_enriched.jsonl
//   - travail/mesr_inpi_ai_families.json + travail/sirene_cache.json
//   - travail/oecd_patents.json
//   - travail/epo_dashboard_2025.json
// Et verifie a 0 ecart :
//   1. sortie/donnees.json & sortie/deposants.json
//   2. agent-ia-pro/src/data/brevets-ia.json & 8 fichiers CSV CC BY 4.0
//   3. Zero nom personnel d'inventeur (RGPD), zero tiret cadratin/demi-cadratin, zero mention interdite
// Usage : node scripts/verif.mjs [dossier_donnees] [dossier_site]
import fs from 'node:fs';
import path from 'node:path';

const DATA_DIR = process.argv[2] ?? 'C:/Dev/_donnees/brevets-ia-souverainete';
const SITE_DIR = process.argv[3] ?? 'C:/Dev/agent-ia-pro';

let passed = 0;
let failed = 0;
const errors = [];

const check = (label, got, exp, tol = 0) => {
  const ok = tol > 0 ? Math.abs(Number(got) - Number(exp)) <= tol : got === exp;
  if (ok) {
    passed++;
  } else {
    failed++;
    errors.push(`ECART [${label}]: attendu=${exp}, obtenu=${got}`);
  }
};

const EU27 = new Set([
  'AT', 'BE', 'BG', 'HR', 'CY', 'CZ', 'DK', 'EE', 'FI', 'FR', 'DE', 'GR',
  'HU', 'IE', 'IT', 'LV', 'LT', 'LU', 'MT', 'NL', 'PL', 'PT', 'RO', 'SK',
  'SI', 'ES', 'SE',
]);
const AI_DOMS = ['ml_dl', 'nlp', 'vision', 'agents_raisonnement'];

console.log('1. Lecture independante de travail/epo_apps_enriched.jsonl...');
const lines = fs.readFileSync(path.join(DATA_DIR, 'travail/epo_apps_enriched.jsonl'), 'utf8').split(/\r?\n/).filter(Boolean);
const seen = new Set();
const allRecs = [];
for (const line of lines) {
  const r = JSON.parse(line);
  if (seen.has(r.app)) continue;
  seen.add(r.app);
  allRecs.push(r);
}

const aiRecs = allRecs.filter((r) => r.domains.some((d) => d !== 'quantum_control'));
const qOnly = allRecs.filter((r) => r.domains.length === 1 && r.domains[0] === 'quantum_control');
const qAll = allRecs.filter((r) => r.domains.includes('quantum_control'));

const D = JSON.parse(fs.readFileSync(path.join(DATA_DIR, 'sortie/donnees.json'), 'utf8'));
const DEP = JSON.parse(fs.readFileSync(path.join(DATA_DIR, 'sortie/deposants.json'), 'utf8'));

// Controle 1 : Totaux corpus & quantique
check('total_oeb_extraits', D.meta.total_oeb_extraits, allRecs.length);
check('total_oeb_ia', D.meta.total_oeb_ia, aiRecs.length);
check('quantum_only_purges', D.meta.quantum_only_purges, qOnly.length);
check('quantum_all', D.meta.quantum_all, qAll.length);
check('quantum_hybride_conserves', D.meta.quantum_hybride_conserves, qAll.length - qOnly.length);

// Controle 2 : Date max 2026 & YTD comparable
const dates2026 = aiRecs.filter((r) => r.pub_date.startsWith('2026')).map((r) => r.pub_date).sort();
const max2026 = dates2026[dates2026.length - 1];
const maxMD = max2026.slice(5);
check('oeb_docdb_cutoff', D.meta.oeb_docdb_cutoff, max2026);

// Controle 3 : Series annuelles, domaines, B1, YTD, blocs
const byYr = {};
for (let y = 2015; y <= 2026; y++) {
  byYr[String(y)] = {
    total: 0, b1: 0, ml_dl: 0, nlp: 0, vision: 0, agents_raisonnement: 0,
    qOnly: 0, qAll: 0, US: 0, CN: 0, EU27: 0, DE: 0, FR: 0, JP: 0, KR: 0, GB: 0,
  };
}
let ytd25 = { total: 0, ml_dl: 0, nlp: 0, vision: 0, agents_raisonnement: 0, US: 0, CN: 0, EU27: 0, DE: 0, FR: 0 };
let ytd26 = { total: 0, ml_dl: 0, nlp: 0, vision: 0, agents_raisonnement: 0, US: 0, CN: 0, EU27: 0, DE: 0, FR: 0 };

for (const r of qAll) {
  const y = r.pub_date.slice(0, 4);
  if (byYr[y]) {
    byYr[y].qAll++;
    if (r.domains.length === 1 && r.domains[0] === 'quantum_control') byYr[y].qOnly++;
  }
}

const sovInvFrac = {};
const sovApFrac = {};
const sovFuite = {};
const sovCapt = {};
let sovBoth = 0;
let eu27InvFrac = 0, eu27ApFrac = 0, eu27Fuite = 0, eu27Capt = 0;
let frEntier = 0, frWithInpi = 0;
const paysFracTot = {};
const paysEntTot = {};
let eu27FracTot = 0, eu27EntTot = 0;

for (const r of aiRecs) {
  const y = r.pub_date.slice(0, 4);
  const b = byYr[y];
  if (!b) continue;
  const doms = r.domains.filter((d) => AI_DOMS.includes(d));
  const apSet = [...new Set(r.applicants.map((a) => a.country).filter(Boolean))];
  const invSet = [...new Set(r.inventor_countries.filter(Boolean))];

  const targets = [b];
  if (y === '2025' && r.pub_date.slice(5) <= maxMD) targets.push(ytd25);
  if (y === '2026' && r.pub_date.slice(5) <= maxMD) targets.push(ytd26);

  for (const t of targets) {
    t.total++;
    if (t.b1 !== undefined && r.granted_b1) t.b1++;
    for (const d of doms) t[d]++;
    if (apSet.length) {
      const w = 1 / apSet.length;
      for (const cc of apSet) {
        if (cc in t) t[cc] += w;
        if (EU27.has(cc)) t.EU27 += w;
      }
    }
  }

  if (apSet.length) {
    const w = 1 / apSet.length;
    for (const cc of apSet) {
      paysFracTot[cc] = (paysFracTot[cc] || 0) + w;
      paysEntTot[cc] = (paysEntTot[cc] || 0) + 1;
      if (EU27.has(cc)) eu27FracTot += w;
    }
    if (apSet.some((cc) => EU27.has(cc))) eu27EntTot++;
  }
  if (apSet.includes('FR')) {
    frEntier++;
    if (r.has_fr_family_member) frWithInpi++;
  }

  if (apSet.length && invSet.length) {
    sovBoth++;
    const wap = 1 / apSet.length;
    const winv = 1 / invSet.length;
    for (const cc of apSet) {
      sovApFrac[cc] = (sovApFrac[cc] || 0) + wap;
      if (!invSet.includes(cc)) sovCapt[cc] = (sovCapt[cc] || 0) + 1;
    }
    for (const cc of invSet) {
      sovInvFrac[cc] = (sovInvFrac[cc] || 0) + winv;
      if (!apSet.includes(cc)) sovFuite[cc] = (sovFuite[cc] || 0) + 1;
    }
    const euAp = apSet.filter((cc) => EU27.has(cc));
    const euInv = invSet.filter((cc) => EU27.has(cc));
    if (euAp.length) {
      eu27ApFrac += euAp.length * wap;
      if (!euInv.length) eu27Capt++;
    }
    if (euInv.length) {
      eu27InvFrac += euInv.length * winv;
      if (!euAp.length) eu27Fuite++;
    }
  }
}

for (const row of D.annuel) {
  const b = byYr[row.annee];
  check(`annuel_${row.annee}_total`, row.total, b.total);
  check(`annuel_${row.annee}_b1`, row.b1, b.b1);
  check(`annuel_${row.annee}_ml`, row.ml_dl, b.ml_dl);
  check(`annuel_${row.annee}_nlp`, row.nlp, b.nlp);
  check(`annuel_${row.annee}_vis`, row.vision, b.vision);
  check(`annuel_${row.annee}_ag`, row.agents_raisonnement, b.agents_raisonnement);
  check(`annuel_${row.annee}_qOnly`, row.quantum_only, b.qOnly);
  check(`annuel_${row.annee}_US`, row.blocs.US, Number(b.US.toFixed(1)), 0.11);
  check(`annuel_${row.annee}_CN`, row.blocs.CN, Number(b.CN.toFixed(1)), 0.11);
  check(`annuel_${row.annee}_EU27`, row.blocs.EU27, Number(b.EU27.toFixed(1)), 0.11);
  check(`annuel_${row.annee}_DE`, row.blocs.DE, Number(b.DE.toFixed(1)), 0.11);
  check(`annuel_${row.annee}_FR`, row.blocs.FR, Number(b.FR.toFixed(1)), 0.11);
}

// YTD checks
for (const k of ['total', 'ml_dl', 'nlp', 'vision', 'agents_raisonnement']) {
  check(`ytd25_${k}`, D.synthese.ytd_comparable.y2025[k], ytd25[k]);
  check(`ytd26_${k}`, D.synthese.ytd_comparable.y2026[k], ytd26[k]);
}
for (const k of ['US', 'CN', 'EU27', 'DE', 'FR']) {
  check(`ytd25_${k}`, D.synthese.ytd_comparable.y2025[k], Number(ytd25[k].toFixed(1)), 0.11);
  check(`ytd26_${k}`, D.synthese.ytd_comparable.y2026[k], Number(ytd26[k].toFixed(1)), 0.11);
}

// Pays & Souverainete checks
check('fr_total_entier', D.synthese.fr_total_entier, frEntier);
check('fr_avec_membre_inpi', D.synthese.fr_avec_membre_inpi, frWithInpi);
check('sov_couverture_n', D.meta.sov_couverture_n, sovBoth);

for (const cc of ['US', 'CN', 'JP', 'DE', 'KR', 'FR', 'GB', 'NL', 'SE', 'CH', 'KY', 'BB']) {
  const p = D.pays.find((x) => x.code === cc);
  check(`pays_${cc}_frac`, p.total_frac, Number((paysFracTot[cc] || 0).toFixed(1)), 0.11);
  check(`pays_${cc}_entier`, p.total_entier, paysEntTot[cc] || 0);
}
const pEu = D.pays.find((x) => x.code === 'EU27');
check('pays_EU27_frac', pEu.total_frac, Number(eu27FracTot.toFixed(1)), 0.11);
check('pays_EU27_entier', pEu.total_entier, eu27EntTot);

for (const cc of ['FR', 'DE', 'GB', 'NL', 'SE', 'CH', 'IE', 'US', 'CN', 'JP', 'KR']) {
  const s = D.souverainete.pays.find((x) => x.code === cc);
  check(`sov_${cc}_inv_frac`, s.invente_frac, Number((sovInvFrac[cc] || 0).toFixed(1)), 0.11);
  check(`sov_${cc}_ap_frac`, s.detenu_frac, Number((sovApFrac[cc] || 0).toFixed(1)), 0.11);
  check(`sov_${cc}_fuite`, s.fuite_pure, sovFuite[cc] || 0);
  check(`sov_${cc}_capt`, s.captation_pure, sovCapt[cc] || 0);
}
const sEu = D.souverainete.pays.find((x) => x.code === 'EU27');
check('sov_EU27_inv_frac', sEu.invente_frac, Number(eu27InvFrac.toFixed(1)), 0.11);
check('sov_EU27_ap_frac', sEu.detenu_frac, Number(eu27ApFrac.toFixed(1)), 0.11);
check('sov_EU27_fuite', sEu.fuite_pure, eu27Fuite);
check('sov_EU27_capt', sEu.captation_pure, eu27Capt);

// Controle 4 : MESR / INPI tunnel independant
console.log('2. Lecture independante de travail/mesr_inpi_ai_families.json...');
const mesr = JSON.parse(fs.readFileSync(path.join(DATA_DIR, 'travail/mesr_inpi_ai_families.json'), 'utf8'));
const demsByFid = new Map();
for (const dm of mesr.demandes) {
  if (!demsByFid.has(dm.nr_famille_docdb)) demsByFid.set(dm.nr_famille_docdb, new Set());
  if (dm.autorite_demande) demsByFid.get(dm.nr_famille_docdb).add(dm.autorite_demande);
}
let mesr2015 = 0, mesrFr = 0, frSeul = 0, frEp = 0, frWo = 0, frUs = 0;
for (const f of mesr.familles) {
  const d1 = (f.date_premiere_demande || '').slice(0, 4);
  const p1 = (f.date_premiere_publication || '').slice(0, 4);
  if (!((d1 && d1 >= '2015') || (p1 && p1 >= '2015'))) continue;
  mesr2015++;
  const auths = demsByFid.get(f.nr_famille_docdb) || new Set();
  if (!auths.has('FR')) continue;
  mesrFr++;
  const hasEp = auths.has('EP') || f.demande_oeb === 'vrai';
  const hasWo = auths.has('WO') || f.demande_internationale === 'vrai';
  const hasUs = auths.has('US');
  if (hasEp) frEp++;
  if (hasWo) frWo++;
  if (hasUs) frUs++;
  if (!(hasEp || hasWo || hasUs) && auths.size === 1) frSeul++;
}
check('mesr_familles_2015_plus', D.meta.mesr_familles_2015_plus, mesr2015);
check('mesr_familles_fr_inpi', D.meta.mesr_familles_fr_inpi, mesrFr);
check('inpi_tunnel_fr_seul', D.france.inpi_tunnel_total.fr_seul, frSeul);
check('inpi_tunnel_avec_ep', D.france.inpi_tunnel_total.avec_ep, frEp);
check('inpi_tunnel_avec_wo', D.france.inpi_tunnel_total.avec_wo, frWo);
check('inpi_tunnel_avec_us', D.france.inpi_tunnel_total.avec_us, frUs);

// Controle 5 : OCDE & EPO Dashboard 2025
console.log('3. Lecture independante de travail/oecd_patents.json & epo_dashboard_2025.json...');
const oecd = JSON.parse(fs.readFileSync(path.join(DATA_DIR, 'travail/oecd_patents.json'), 'utf8'));
const dash = JSON.parse(fs.readFileSync(path.join(DATA_DIR, 'travail/epo_dashboard_2025.json'), 'utf8'));
const pctFra2024 = oecd.ai.find((r) => r.authority === '9P50_1' && r.measure === 'AP' && r.role === 'INVENTOR' && r.area === 'FRA' && String(r.year) === '2024');
const pctUsa2024 = oecd.ai.find((r) => r.authority === '9P50_1' && r.measure === 'AP' && r.role === 'INVENTOR' && r.area === 'USA' && String(r.year) === '2024');
const pctChn2024 = oecd.ai.find((r) => r.authority === '9P50_1' && r.measure === 'AP' && r.role === 'INVENTOR' && r.area === 'CHN' && String(r.year) === '2024');
check('oecd_pct_fra_2024', D.oecd.pct_inventeur_2015_2024.FRA['2024'], Number(pctFra2024.value.toFixed(1)), 0.05);
check('oecd_pct_usa_2024', D.oecd.pct_inventeur_2015_2024.USA['2024'], Number(pctUsa2024.value.toFixed(1)), 0.05);
check('oecd_pct_chn_2024', D.oecd.pct_inventeur_2015_2024.CHN['2024'], Number(pctChn2024.value.toFixed(1)), 0.05);
check('epo_dash_fr_2025', D.intensite_ia_oeb.find((x) => x.code === 'FR').total_oeb_2025, dash.apps_by_country_2016_2025.FR.years['2025']);
check('epo_dash_de_2025', D.intensite_ia_oeb.find((x) => x.code === 'DE').total_oeb_2025, dash.apps_by_country_2016_2025.DE.years['2025']);
check('epo_dash_us_2025', D.intensite_ia_oeb.find((x) => x.code === 'US').total_oeb_2025, dash.apps_by_country_2016_2025.US.years['2025']);

// Controle 6 : Verification des fichiers generes dans le site (JSON + 8 CSV + RGPD + Zero tiret long)
if (fs.existsSync(path.join(SITE_DIR, 'src/data/brevets-ia.json'))) {
  console.log('4. Verification des JSON et 8 CSV dans', SITE_DIR);
  const siteD = JSON.parse(fs.readFileSync(path.join(SITE_DIR, 'src/data/brevets-ia.json'), 'utf8'));
  check('site_json_total_ia', siteD.meta.total_oeb_ia, aiRecs.length);
  check('site_json_deposants', siteD.meta.deposants_indexes, DEP.length);

  const expectedCsvs = [
    ['evolution-2015-2026', 12],
    ['pays-2015-2026', D.pays.length],
    ['souverainete-inventeurs-deposants', D.souverainete.pays.length],
    ['fuites-france-acteurs', D.souverainete.fr_fuites_top_acteurs.length],
    ['deposants-consolides-2015-2026', DEP.length],
    ['france-inpi-tunnel-regions', Object.keys(D.france.inpi_tunnel_par_cat).length + D.france.regions_inpi_sirene.length],
    ['co-depots-public-prive-france', D.france.co_depots_public_prive.length],
    ['ocde-ip5-pct-2015-2024', null],
  ];

  for (const [slug, expRows] of expectedCsvs) {
    const p = path.join(SITE_DIR, `public/donnees/brevets-ia-${slug}.csv`);
    check(`csv_exists_${slug}`, fs.existsSync(p), true);
    if (fs.existsSync(p)) {
      const txt = fs.readFileSync(p, 'utf8');
      check(`csv_bom_${slug}`, txt.charCodeAt(0) === 0xFEFF, true);
      check(`csv_nodash_${slug}`, /[—–]/.test(txt), false);
      check(`csv_noforbidden_${slug}`, /Santori|Romano Stathis|dac\.consulting|chatbot-entreprise/i.test(txt), false);
      const dataLines = txt.replace(/^\uFEFF/, '').trim().split(/\r?\n/).slice(1);
      if (expRows !== null) check(`csv_rows_${slug}`, dataLines.length, expRows);
      else check(`csv_rows_nonempty_${slug}`, dataLines.length > 100, true);
    }
  }
}

// Controle 7 : RGPD (aucun champ inventor_name dans sortie ni dans raw JSONL, aucun deposant personne physique)
check('rgpd_no_inventor_names_jsonl', allRecs.some((r) => 'inventor_names' in r || 'inventors' in r), false);
const personLeakRe = /^[A-ZÀ-Ÿ][a-zà-ÿ\-']+(?:\s+[A-ZÀ-Ÿ][a-zà-ÿ\-']+)?,\s+[A-ZÀ-Ÿ][a-zà-ÿ\.]+/;
const corpHintRe = /\b(inc|llc|ltd|limited|corp|corporation|gmbh|ag|sa|sas|sasu|sarl|bv|nv|ab|oy|plc|se|spa|srl|co|group|holding|holdings|technologies|technology|systems|labs|laboratories|research|institute|institut|universit|centre|center|fondation|foundation|hospital|hopital|solutions|services|industries|software|electronics|semiconductor|robotics|medical|health|automotive|motors|energy|telecom|communications|network|networks|bank|financial|company|cie|incorporated)\b/i;
const isPerson = (n) => personLeakRe.test(n) && !corpHintRe.test(n);
check('rgpd_no_person_in_fuites', D.souverainete.fr_fuites_top_acteurs.some((x) => isPerson(x.nom)), false);
check('rgpd_no_person_in_deposants', DEP.some((x) => isPerson(x.nom)), false);
const rawSiteJson = fs.existsSync(path.join(SITE_DIR, 'src/data/brevets-ia.json'))
  ? fs.readFileSync(path.join(SITE_DIR, 'src/data/brevets-ia.json'), 'utf8')
  : fs.readFileSync(path.join(DATA_DIR, 'sortie/donnees.json'), 'utf8');
check('json_nodash', /[—–]/.test(rawSiteJson), false);
check('json_noforbidden', /Santori|Romano Stathis|dac\.consulting|chatbot-entreprise/i.test(rawSiteJson), false);

console.log(`\nRESULTAT DOUBLE VERIFICATION : ${passed} controles OK, ${failed} ecart(s).`);
if (errors.length) {
  console.error(errors.join('\n'));
  process.exit(1);
}
