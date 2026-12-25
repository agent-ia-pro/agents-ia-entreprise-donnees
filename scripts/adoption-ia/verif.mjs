// Second calcul, indépendant du premier : autre langage, autre algorithme (ajustement proportionnel itératif sur un tableau à trois entrées), lecture directe des sources.
import fs from 'node:fs'; const B='../brut/', D=JSON.parse(fs.readFileSync('../sortie/donnees.json','utf8'));
let n=0,ko=[]; const ok=(nom,a,b,tol=0.051)=>{n++; if(a==null&&b==null)return; if(a==null||b==null||Math.abs(a-b)>tol)ko.push([nom,a,b]);};
const csv=(f,sep=',')=>{const t=fs.readFileSync(B+f,'utf8').replace(/^\uFEFF/,'');const R=[];let r=[''],q=false;for(let i=0;i<t.length;i++){const c=t[i];if(q){if(c==='"'){if(t[i+1]==='"'){r[r.length-1]+='"';i++}else q=false}else r[r.length-1]+=c}else if(c==='"')q=true;else if(c===sep)r.push('');else if(c==='\n'){R.push(r);r=['']}else if(c!=='\r')r[r.length-1]+=c}if(r.length>1)R.push(r);const h=R.shift();return R.map(x=>Object.fromEntries(h.map((k,i)=>[k,x[i]])))};
const num=x=>x===''||x==null?null:+x;
const js=(f)=>{const j=JSON.parse(fs.readFileSync(B+f,'utf8'));return k=>{let p=0;j.id.forEach((d,i)=>{const ix=j.dimension[d].category.index;const c=k[d]??Object.keys(ix)[0];p=p*j.size[i]+(ix[c]??NaN)});return j.value[p]??null}};
const K=['10-49','50-249','GE250'], Z={'10-49':['10-19','20-49'],'50-249':['50-249'],'GE250':['GE250']};
// 1. valeurs publiées Eurostat, relues à la source
const ts=csv('isoc_e_aits.csv').filter(d=>d.unit==='PC_ENT'), ixs=new Map(ts.map(d=>[[d.geo,d.sizeclas,d.ai_tech,d.TIME_PERIOD].join('|'),num(d.OBS_VALUE)]));
for(const g in D.series)for(const k in D.series[g])for(const a in D.series[g][k])ok(`serie ${g} ${k} ${a}`,D.series[g][k][a],ixs.get([g,k,'ANY',a].join('|'))??null,1e-9);
for(const g in D.taille)for(const k in D.taille[g])for(const t in D.taille[g][k])ok(`taille ${g} ${k} ${t}`,D.taille[g][k][t],ixs.get([g,k,t,'2026'].join('|'))??null,1e-9);
const tn=csv('isoc_e_aitn.csv').filter(d=>d.unit==='PC_ENT'), ixn=new Map(tn.map(d=>[[d.geo,d.nace_r2_1,d.ai_tech,d.TIME_PERIOD].join('|'),num(d.OBS_VALUE)]));
for(const g in D.secteur)for(const s in D.secteur[g])for(const t in D.secteur[g][s])for(const a in D.secteur[g][s][t])ok(`secteur ${g} ${s} ${t} ${a}`,D.secteur[g][s][t][a],ixn.get([g,s,t,a].join('|'))??null,1e-9);
const a2=js('ain2_any.json'); 
// 2. effectifs
const sbs=js('sbs25_ent.json'), S={'C10-C18':[10,18],'C19-C23':[19,23],'C24_C25':[24,25],'C26-C33':[26,33]};
const cnt=(c,k,g='FR')=>{let t=0;for(const z of Z[k]){const v=sbs({nace_r2_1:c,size_emp:z,geo:g,time:'2025'});if(v==null)return null;t+=v}return t};
const W={}; const SE=['C10-C18','C19-C23','C24_C25','C26-C33','D_E','F','G46','G47','H','I','J','K','M','N','O'];
for(const k of K){for(const s of SE){if(S[s]){let t=0;for(let c=S[s][0];c<=S[s][1];c++)t+=cnt('C'+c,k)??(c===19?3:0);W[s+k]=t}else W[s+k]=s==='D_E'?cnt('D',k)+cnt('E',k):cnt(s,k)} W['C10-C18'+k]=cnt('C',k)-W['C19-C23'+k]-W['C24_C25'+k]-W['C26-C33'+k]}
for(const s of SE)for(const k of K)ok(`effectif ${s} ${k}`,D.croise[s+'|'+k].n,W[s+k],0);
// 3. croisement par ajustement proportionnel itératif : tableau (secteur, taille, usage oui/non), graine = rapport des cotes appris aux Pays-Bas
const G=JSON.parse(fs.readFileSync('../sortie/graine.json','utf8'));
for(const [t,cle] of [['ANY','any'],['GE2','ge2'],['GE3','ge3']]){
  const T={};for(const s of SE)for(const k of K){const o=Math.exp(G[s+'|'+k]);T[s+k]=[W[s+k]*o/(1+o),W[s+k]/(1+o)]}
  const rs=s=>(ixn.get(['FR',s,t,'2026'].join('|'))??ixn.get(['FR','N',t,'2026'].join('|')))/100, rk=k=>ixs.get(['FR',k,t,'2026'].join('|'))/100;
  for(let i=0;i<4000;i++){
    for(const s of SE){const w=K.reduce((a,k)=>a+W[s+k],0);for(const u of[0,1]){const c=w*(u?1-rs(s):rs(s)),x=K.reduce((a,k)=>a+T[s+k][u],0);for(const k of K)T[s+k][u]*=c/x}}
    for(const s of SE)for(const k of K){const x=W[s+k]/(T[s+k][0]+T[s+k][1]);T[s+k][0]*=x;T[s+k][1]*=x}
    for(const k of K){const w=SE.reduce((a,s)=>a+W[s+k],0);for(const u of[0,1]){const c=w*(u?1-rk(k):rk(k)),x=SE.reduce((a,s)=>a+T[s+k][u],0);for(const s of SE)T[s+k][u]*=c/x}}
    for(const s of SE)for(const k of K){const x=W[s+k]/(T[s+k][0]+T[s+k][1]);T[s+k][0]*=x;T[s+k][1]*=x}
  }
  let m=0;for(const s of SE)for(const k of K){const v=100*T[s+k][0]/W[s+k];m=Math.max(m,Math.abs(v-D.croise[s+'|'+k][cle]));ok(`croise ${t} ${s} ${k}`,D.croise[s+'|'+k][cle],v,0.35)}
  console.log(t,'écart maximal entre les deux méthodes :',m.toFixed(2),'point');
}
// 4. France Num : taux 2025 recalculés à partir des 11 021 réponses individuelles, puis comparés à la table publiée
const TF={'A - 0 salarié':'0','B - 1 à 9 salariés':'1-9','C - 10 à 49 salariés':'10-49','D - 50 à 249 salariés':'50-249'}, SF={'Agriculture':'agriculture','Industrie':'industrie','Bâtiment - Construction':'construction','Commerce (détail et gros)':'commerce','Transport - Logistique':'transport','Hébergement - Restauration':'hotellerie','Nouvelles technologies - Information - Communication':'numerique','Services spécialisés - Techniques':'specialises','Services à la personne':'personne','Activités financières - Assurances':'finance','Z - Autre':'autre'};
const m={},rg={};for(const d of csv('ia_bfn2025.csv',';')){if(d.question!=='Q4_9')continue;const w=+d.poids,o=d.libelle_reponse==='Oui'?w:0;for(const s of[SF[d.secteurs_unifies],'T'])for(const t of[TF[d.taille_etablissement],'T']){const x=m[s+'|'+t]??=[0,0,0];x[0]+=o;x[1]+=w;x[2]++}const y=rg[d.region.startsWith("Provence")?"Provence-Alpes-Côte d’Azur et Corse":d.region]??=[0,0];y[0]+=o;y[1]+=w}
for(const c in D.francenum)if(m[c])ok('France Num 2025 '+c,D.francenum[c].any25,100*m[c][0]/m[c][1]);
for(const r in D.regions)if(rg[r])ok('région 2025 '+r,D.regions[r]['2025'],100*rg[r][0]/rg[r][1]);
const q=csv('fnum_ratios.csv',';').filter(d=>d.annee==='2026'&&d.region==='Toutes régions'&&d.libelle_reponse==='Oui'); TF['Toutes tailles']='T';SF['Tous secteurs']='T';
for(const d of q){const c=SF[d.secteur]+'|'+TF[d.taille],x=D.francenum[c];if(!x)continue;const v=100*(+d.poids_reponse)/(+d.poids_question);if(d.code_unifie==='801')ok('France Num 2026 '+c,x.any,v);else if(x.usages[d.code_unifie]!==undefined)ok('usage 2026 '+c+d.code_unifie,x.usages[d.code_unifie],v)}
// 5. retards
for(const k in D.retard)for(const g in D.retard[k]){const niv=ixs.get(['FR',k,'ANY','2026'].join('|'));let r=null;const A=[2021,2023,2024,2025,2026].map(a=>[a,ixs.get([g,k,'ANY',a].join('|'))]).filter(x=>x[1]!=null);if(A.length&&A.at(-1)[1]>=niv){for(let i=A.length-1;i>0;i--)if(A[i-1][1]<niv&&A[i][1]>=niv){r=A[i-1][0]+(A[i][0]-A[i-1][0])*(niv-A[i-1][1])/(A[i][1]-A[i-1][1]);break}r??='avant'}
 if(typeof r==='string')ok('retard '+k+g,D.retard[k][g]===r?0:1,0);else ok('retard '+k+g,D.retard[k][g],r,1e-6)}
// 6. freins et acquisition
for(const [f,dim,row,cle,u] of [['isoc_e_airnus.csv','reason','sizeclas','taille','PC_ENT_AI_EC'],['isoc_e_airnun.csv','reason','nace_r2_1','secteur','PC_ENT_AI_EC'],['isoc_e_airnus.csv','reason','sizeclas','taille_ent','PC_ENT']]){const I=new Map(csv(f).filter(d=>d.unit===u&&d.TIME_PERIOD==='2026').map(d=>[[d.geo,d[row],d[dim]].join('|'),num(d.OBS_VALUE)]));for(const g in D.freins)for(const r in D.freins[g][cle])for(const c in D.freins[g][cle][r])ok(`frein ${g} ${r} ${c}`,D.freins[g][cle][r][c],I.get([g,r,c].join('|')),1e-9)}
// 7. horloge des secteurs et des tailles : recalculée en remontant le temps mois par mois sur la série interpolée
{const A=[2021,2023,2024,2025,2026], lin=(S,t)=>{for(let i=1;i<A.length;i++)if(t<=A[i]+1e-12)return S[i-1]+(S[i]-S[i-1])*(t-A[i-1])/(A[i]-A[i-1])};
 const nat=A.map(a=>ixs.get(['FR','GE10','ANY',a].join('|')));
 const recule=(S,niveau)=>{for(let n=0;n<=60*50;n++){const t=2026-n/600;if(t<2021)return null;if(lin(S,t)<niveau-1e-9)return n/50}return null};
 const EQ={'J':'J58-J60','K':'J','N':'M','O':'N'};
 for(const s in D.horloge.secteurs){const S=A.map(a=>a===2026?ixn.get(['FR',s,'ANY',a].join('|')):a2({nace_r2:EQ[s]??s,geo:'FR',time:String(a)}));if(S[4]==null||S.includes(null)){if(D.horloge.secteurs[s]!=null)ko.push(['horloge '+s,D.horloge.secteurs[s],null]);n++;continue}
  const v=S[4]>=nat[4]?recule(S,nat[4]):-recule(nat,S[4]);ok('horloge '+s,D.horloge.secteurs[s],v,0.15)}
 for(const k in D.horloge.tailles){const S=A.map(a=>ixs.get(['FR',k,'ANY',a].join('|')));const v=S[4]>=nat[4]?recule(S,nat[4]):-recule(nat,S[4]);ok('horloge '+k,D.horloge.tailles[k],v,0.15)}
 for(const g in D.horloge.pays){const S=A.map(y=>ixs.get([g,'GE10','ANY',y].join('|')));const v=S[4]>=nat[4]?recule(S,nat[4]):-recule(nat,S[4]);ok('horloge '+g,D.horloge.pays[g],v,0.15)}
 let U=0,N=0;for(const s of SE)for(const k of K){U+=D.croise[s+'|'+k].any/100*W[s+k];N+=W[s+k]}ok('entreprises',D.repartition.entreprises,N,0);ok('utilisatrices',D.repartition.utilisatrices,U,60);
 for(const k of K)ok('part taille '+k,D.repartition.par_taille[k],100*SE.reduce((a,s)=>a+D.croise[s+'|'+k].any/100*W[s+k],0)/U,0.12);
 for(const s of SE)ok('part secteur '+s,D.repartition.par_secteur[s],100*K.reduce((a,k)=>a+D.croise[s+'|'+k].any/100*W[s+k],0)/U,0.12);}
console.log(n,'valeurs contrôlées,',ko.length,'écart(s)'); ko.slice(0,20).forEach(x=>console.log(' ',x.join(' ; '))); process.exitCode=ko.length?1:0;
