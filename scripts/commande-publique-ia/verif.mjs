// verif.mjs : Programme independant (Node.js) de double calcul et verification
// Relit travail/decp_enriched.json et travail/boamp_verified.json directement et compare
// chaque chiffre publie dans sortie/donnees.json, sortie/explorateur.json et (optionnel) les CSV.
// Doit terminer avec 0 ecart.
import fs from 'node:fs';
import path from 'node:path';

const BASE = process.argv[2] ?? 'C:/Dev/_donnees/commande-publique-ia';
const SITE = process.argv[3] ?? null;

const raw = JSON.parse(fs.readFileSync(path.join(BASE, 'travail/decp_enriched.json'), 'utf8'));
const boamp = JSON.parse(fs.readFileSync(path.join(BASE, 'travail/boamp_verified.json'), 'utf8'));
const D = JSON.parse(fs.readFileSync(path.join(BASE, 'sortie/donnees.json'), 'utf8'));
const EXP = JSON.parse(fs.readFileSync(path.join(BASE, 'sortie/explorateur.json'), 'utf8'));

let checks = 0;
let ecarts = 0;
const eq = (label, a, b, tol = 1) => {
  checks++;
  const ok = typeof a === 'number' && typeof b === 'number' ? Math.abs(a - b) <= tol : a === b;
  if (!ok) {
    ecarts++;
    console.error(`ECART [${label}]: attendu=${b} observe=${a}`);
  }
};

// Recompute contract type independently
function typeContrat(c) {
  if (c.acheteur.famille === 'centrales_achat') return 'centrale_achat';
  const obj = (c.objet || '').toLowerCase();
  const nat = (c.nature || '').toLowerCase();
  if (c.idAccordCadre || /march[ée] subs[ée]quent|\bms\s+\d|bon[s]? de commande/i.test(obj)) return 'marche_ferme';
  if (nat.includes('accord-cadre') || obj.includes('accord-cadre') || obj.includes('accord cadre') || obj.includes("système d'acquisition") || obj.includes('système d’acquisition')) return 'accord_cadre_direct';
  return 'marche_ferme';
}

const coeur = raw.filter((c) => c.final.verdict === 'IA_COEUR');
const agents = raw.filter((c) => c.final.is_agent_ia === true);

// 1. Synthese globals
const sumM = (arr) => Math.round(arr.reduce((s, c) => s + Number(c.montant_consolide || 0), 0));
eq('synthese.coeur.nb', D.synthese.coeur.nb_marches, coeur.length, 0);
eq('synthese.coeur.eur', D.synthese.coeur.montant_eur, sumM(coeur), 2);
eq('synthese.elargi.nb', D.synthese.elargi.nb_marches, raw.length, 0);
eq('synthese.elargi.eur', D.synthese.elargi.montant_eur, sumM(raw), 2);
eq('synthese.agents.nb', D.synthese.agents.nb_marches, agents.length, 0);
eq('synthese.agents.eur', D.synthese.agents.montant_eur, sumM(agents), 2);

// 2. Contract type sums equal totals
for (const [sc, arr] of [['coeur', coeur], ['elargi', raw], ['agents', agents]]) {
  const byTc = { marche_ferme: 0, accord_cadre_direct: 0, centrale_achat: 0 };
  const byTcN = { marche_ferme: 0, accord_cadre_direct: 0, centrale_achat: 0 };
  for (const c of arr) {
    const tc = typeContrat(c);
    byTc[tc] += Number(c.montant_consolide || 0);
    byTcN[tc]++;
  }
  for (const tc of Object.keys(byTc)) {
    eq(`synthese.${sc}.tc.${tc}.nb`, D.synthese[sc].par_type_contrat[tc].nb, byTcN[tc], 0);
    eq(`synthese.${sc}.tc.${tc}.eur`, D.synthese[sc].par_type_contrat[tc].montant_eur, Math.round(byTc[tc]), 2);
  }
  const sumTc = Object.values(D.synthese[sc].par_type_contrat).reduce((s, x) => s + x.montant_eur, 0);
  eq(`synthese.${sc}.tc_sum`, sumTc, D.synthese[sc].montant_eur, 3);
}

// 3. Annual sums (2020-2026) + BOAMP
for (const row of D.annuel) {
  const y = row.annee;
  const yc = coeur.filter((c) => c.annee === y);
  const ye = raw.filter((c) => c.annee === y);
  const ya = agents.filter((c) => c.annee === y);
  eq(`annuel.${y}.coeur.nb`, row.coeur.nb, yc.length, 0);
  eq(`annuel.${y}.coeur.eur`, row.coeur.montant_eur, sumM(yc), 2);
  eq(`annuel.${y}.elargi.nb`, row.elargi.nb, ye.length, 0);
  eq(`annuel.${y}.elargi.eur`, row.elargi.montant_eur, sumM(ye), 2);
  eq(`annuel.${y}.agents.nb`, row.agents.nb, ya.length, 0);
  eq(`annuel.${y}.agents.eur`, row.agents.montant_eur, sumM(ya), 2);
  const bRecs = boamp.records.filter((r) => (r.dateparution || '').slice(0, 4) === y);
  eq(`annuel.${y}.boamp.total`, row.boamp.total_avis, bRecs.length, 0);
  eq(`annuel.${y}.boamp.ao`, row.boamp.ao_avis, bRecs.filter((r) => r.nature === 'APPEL_OFFRE').length, 0);
  eq(`annuel.${y}.boamp.attr`, row.boamp.attributions, bRecs.filter((r) => r.nature === 'ATTRIBUTION').length, 0);
}
eq('annuel.sum.coeur.eur', D.annuel.reduce((s, r) => s + r.coeur.montant_eur, 0), D.synthese.coeur.montant_eur, 5);
eq('annuel.sum.elargi.eur', D.annuel.reduce((s, r) => s + r.elargi.montant_eur, 0), D.synthese.elargi.montant_eur, 5);

// 4. Buyer families sum to 100%
const sumBfC = D.acheteurs_familles.reduce((s, f) => s + f.coeur.montant_eur, 0);
const sumBfE = D.acheteurs_familles.reduce((s, f) => s + f.elargi.montant_eur, 0);
eq('acheteurs_familles.sum.coeur', sumBfC, D.synthese.coeur.montant_eur, 5);
eq('acheteurs_familles.sum.elargi', sumBfE, D.synthese.elargi.montant_eur, 5);
for (const f of D.acheteurs_familles) {
  const fc = coeur.filter((c) => c.acheteur.famille === f.code);
  const fe = raw.filter((c) => c.acheteur.famille === f.code);
  eq(`bf.${f.code}.coeur.nb`, f.coeur.nb, fc.length, 0);
  eq(`bf.${f.code}.coeur.eur`, f.coeur.montant_eur, sumM(fc), 2);
  eq(`bf.${f.code}.elargi.nb`, f.elargi.nb, fe.length, 0);
  eq(`bf.${f.code}.elargi.eur`, f.elargi.montant_eur, sumM(fe), 2);
}

// 5. Supplier families (equal split) sum to 100%
const sumPfC = D.prestataires_familles.reduce((s, f) => s + f.coeur.montant_eur, 0);
const sumPfE = D.prestataires_familles.reduce((s, f) => s + f.elargi.montant_eur, 0);
eq('prestataires_familles.sum.coeur', sumPfC, D.synthese.coeur.montant_eur, 6);
eq('prestataires_familles.sum.elargi', sumPfE, D.synthese.elargi.montant_eur, 6);
for (const [sc, arr] of [['coeur', coeur], ['elargi', raw]]) {
  const byF = {};
  for (const c of arr) {
    const tits = c.titulaires || [];
    if (!tits.length) { byF.autre_non_identifie = (byF.autre_non_identifie || 0) + Number(c.montant_consolide); continue; }
    const sh = Number(c.montant_consolide) / tits.length;
    for (const t of tits) byF[t.famille] = (byF[t.famille] || 0) + sh;
  }
  for (const f of D.prestataires_familles) {
    eq(`pf.${sc}.${f.code}.eur`, f[sc].montant_eur, Math.round(byF[f.code] || 0), 2);
  }
}

// 6. Use cases sum to 100%
eq('cas_usage.sum.coeur', D.cas_usage.reduce((s, x) => s + x.coeur.montant_eur, 0), D.synthese.coeur.montant_eur, 6);
eq('cas_usage.sum.elargi', D.cas_usage.reduce((s, x) => s + x.elargi.montant_eur, 0), D.synthese.elargi.montant_eur, 6);
for (const u of D.cas_usage) {
  eq(`cu.${u.code}.coeur.nb`, u.coeur.nb, coeur.filter((c) => c.final.cas_usage === u.code).length, 0);
  eq(`cu.${u.code}.elargi.nb`, u.elargi.nb, raw.filter((c) => c.final.cas_usage === u.code).length, 0);
}

// 7. Regions + non_localises sum to 100%
const nonLocE = sumM(raw.filter((c) => !c.acheteur.region_code));
const nonLocC = sumM(coeur.filter((c) => !c.acheteur.region_code));
eq('regions.sum.elargi', D.regions.reduce((s, r) => s + r.elargi.montant_eur, 0) + nonLocE, D.synthese.elargi.montant_eur, 10);
eq('regions.sum.coeur', D.regions.reduce((s, r) => s + r.coeur.montant_eur, 0) + nonLocC, D.synthese.coeur.montant_eur, 10);

// 8. Explorer integrity + RGPD EI check
eq('explorateur.len', EXP.length, raw.length, 0);
eq('explorateur.sum.elargi', EXP.reduce((s, r) => s + r.m, 0), D.synthese.elargi.montant_eur, Math.ceil(raw.length / 2));
eq('explorateur.sum.coeur', EXP.filter((r) => r.v === 'C').reduce((s, r) => s + r.m, 0), D.synthese.coeur.montant_eur, Math.ceil(coeur.length / 2));
eq('explorateur.agents.nb', EXP.filter((r) => r.ag === 1).length, agents.length, 0);
let rgpdLeaks = 0;
for (const r of EXP) {
  for (const t of r.ts) {
    if (t[3] === 1 && t[0] !== 'Prestataire indépendant (EI)') rgpdLeaks++;
  }
}
eq('explorateur.rgpd_ei_leaks', rgpdLeaks, 0, 0);

// 9. Optional CSV checks when site path given
if (SITE) {
  const csvPath = path.join(SITE, 'public/donnees/commande-publique-ia-marches-verifies-2020-2026.csv');
  if (!fs.existsSync(csvPath)) {
    ecarts++;
    console.error('ECART: CSV marches-verifies introuvable:', csvPath);
  } else {
    const lines = fs.readFileSync(csvPath, 'utf8').replace(/^\uFEFF/, '').trim().split(/\r?\n/);
    eq('csv.marches_verifies.rows', lines.length - 1, raw.length, 0);
    // Check zero em/en-dashes in all commande-publique-ia CSVs
    for (const f of fs.readdirSync(path.join(SITE, 'public/donnees')).filter((x) => x.startsWith('commande-publique-ia-') && x.endsWith('.csv'))) {
      const txt = fs.readFileSync(path.join(SITE, 'public/donnees', f), 'utf8');
      checks++;
      if (/[—–]/.test(txt)) {
        ecarts++;
        console.error('ECART: tiret cadratin/demi-cadratin dans', f);
      }
    }
  }
}

console.log(`VERIFICATION INDEPENDANTE : ${checks} controles, ${ecarts} ecart(s).`);
if (ecarts > 0) process.exit(1);
