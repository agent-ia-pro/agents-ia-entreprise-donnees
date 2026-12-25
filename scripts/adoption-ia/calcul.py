"""Construit sortie/donnees.json : toutes les valeurs publiées par l'observatoire viennent d'ici."""
import json, csv, collections, statistics as st
from lib import *
import valide_nl as nl, valide_fr as fr
SORTIE=os.path.join(os.path.dirname(B),'sortie'); K=['10-49','50-249','GE250']; CH='C10-T951_X_L'
CEE=['AT','BE','BG','CY','CZ','DE','DK','EE','EL','ES','FI','FR','HR','HU','IE','IT','LT','LU','LV','MT','NL','PL','PT','RO','SE','SI','SK']
AN=['2021','2023','2024','2025','2026']; TECH=['TM','PVSG','NLG','ASR','ML','RPA','IR','AR']
out={}
# ---------- 1. Eurostat : tailles, pays, technologies
AITS=collections.defaultdict(dict)
for d in estat('isoc_e_aits.csv',unit='PC_ENT'):
    v=val(d); 
    if v is not None: AITS[d['geo'],d['sizeclas'],d['ai_tech']][d['TIME_PERIOD']]=v
out['taille']={g:{k:{t:AITS[g,k,t].get('2026') for t in ['ANY','GE2','GE3']+TECH} for k in ['GE10']+K} for g in('FR','EU27_2020','DE','DK','NL','ES','IT','BE')}
out['series']={g:{k:{a:AITS[g,k,'ANY'].get(a) for a in AN} for k in ['GE10']+K} for g in ['EU27_2020']+CEE}
def rang(k):
    l=sorted(((AITS[g,k,'ANY'].get('2026'),g) for g in CEE if AITS[g,k,'ANY'].get('2026') is not None),reverse=True); return [i+1 for i,(v,g) in enumerate(l) if g=='FR'][0],len(l)
out['rang_fr']={k:rang(k) for k in ['GE10']+K}
# ---------- 2. Eurostat : secteurs
AITN=collections.defaultdict(dict); FL={}
for d in estat('isoc_e_aitn.csv',unit='PC_ENT'):
    v=val(d); q=(d['geo'],d['nace_r2_1'],d['ai_tech'])
    if v is not None: AITN[q][d['TIME_PERIOD']]=v
    if d['OBS_FLAG']: FL[q+(d['TIME_PERIOD'],)]=d['OBS_FLAG']
SECT={'C10-C18':['C10','C11','C12','C13','C14','C15','C16','C17','C18'],'C19-C23':['C19','C20','C21','C22','C23'],'C24_C25':['C24','C25'],'C26-C33':['C26','C27','C28','C29','C30','C31','C32','C33'],
 'D_E':['D','E'],'F':['F'],'G46':['G46'],'G47':['G47'],'H':['H'],'I':['I'],'J':['J'],'K':['K'],'M':['M'],'N':['N'],'O':['O']}
GR={'C10-C18':'C','C19-C23':'C','C24_C25':'C','C26-C33':'C','G46':'G','G47':'G','J':'J','K':'J','M':'L','N':'M','O':'N'}   # section NACE rév. 2 de la graine
out['secteur']={g:{s:{t:{a:AITN[g,s,t].get(a) for a in AN} for t in ['ANY','GE2','GE3']+TECH} for s in list(SECT)+['C','G','C10-C12','C22_C23','C27_C28','ICT',CH]} for g in('FR','EU27_2020','DE','NL','DK')}
out['drapeaux_fr']={s:FL.get(('FR',s,'ANY','2026'),'') for s in SECT}
# ---------- 3. effectifs d'entreprises (SBS 2025, NACE rév. 2.1)
sbs=JStat('sbs25_ent.json')
def n_ent(geo,s,k):
    t=0
    for c in SECT[s]:
        for z in {'10-49':('10-19','20-49'),'50-249':('50-249',),'GE250':('GE250',)}[k]:
            v=sbs.get(nace_r2_1=c,size_emp=z,geo=geo,time='2025')
            if v is None: return None
            t+=v
    return t
W={(s,k):n_ent('FR',s,k) for s in SECT for k in K}
# Effectifs masqués par le secret (boissons C11, tabac C12, raffinage C19) : déduits par différence avec le total de l'industrie.
def z_(c,k): return sum(sbs.get(nace_r2_1=c,size_emp=z,geo='FR',time='2025') or 0 for z in {'10-49':('10-19','20-49'),'50-249':('50-249',),'GE250':('GE250',)}[k])
C_tot={k:z_('C',k) for k in K}
if W['C19-C23','50-249'] is None: W['C19-C23','50-249']=sum(z_(c,'50-249') for c in SECT['C19-C23'])+3   # C19 : entre 0 et 5 entreprises
for k in K:
    if W['C10-C18',k] is None: W['C10-C18',k]=C_tot[k]-W['C19-C23',k]-W['C24_C25',k]-W['C26-C33',k]
assert None not in W.values()
# ---------- 4. croisement taille x secteur 2026
g,_=fr.graine(); G={(s,k):g.get((GR.get(s,s),k),0.0) for s in SECT for k in K}
json.dump({f'{s}|{k}':v for (s,k),v in G.items()},open(SORTIE+'/graine.json','w'))
print('industrie C total',C_tot,'somme branches',{k:sum(W[s,k] for s in SECT if s.startswith('C')) for k in K},'champ',sum(W.values()))
A2=JStat('ain2_any.json')   # taux 2021-2025 dans l'ancienne nomenclature (NACE rév. 2)
EQ={'C10-C18':'C10-C18','C19-C23':'C19-C23','C24_C25':'C24_C25','C26-C33':'C26-C33','D_E':'D_E','F':'F','G46':'G46','G47':'G47','H':'H','I':'I','J':'J58-J60','K':'J','M':'L','N':'M','O':'N','C':'C','G':'G','C10-C12':'C10-C12','C22_C23':'C22_C23','C27_C28':'C27_C28','ICT':'ICT',CH:'C10-S951_X_K'}
out['serie_secteur']={g_:{s:{**{a:(round(A2.get(nace_r2=EQ[s],geo=g_,time=a),1) if A2.get(nace_r2=EQ[s],geo=g_,time=a) is not None else None) for a in AN[:4]},'2026':AITN[g_,s,'ANY'].get('2026')} for s in EQ} for g_ in('FR','EU27_2020')}
def croise(t,an='2026'):
    rs={}
    for s in SECT:
        v=AITN['FR',s,t].get(an) if an=='2026' else out['serie_secteur']['FR'][s][an]
        if v is None:   # immobilier 2026 : non publié (fiabilité) ; on lui prête le taux des services spécialisés, il pèse 1,8 % du champ, et on ne publie pas la case
            v=AITN['FR','N',t].get(an)
        rs[s]=v/100
    rk={k:AITS['FR',k,t][an]/100 for k in K}
    tot_s=sum(rs[s]*W[s,k] for s in SECT for k in K)/sum(W.values()); tot_k=sum(rk[k]*W[s,k] for s in SECT for k in K)/sum(W.values())
    P,a,b,n=cale(W,rs,rk,G,it=3000,tol=1e-9)
    ec=max(abs(sum(P[s,k]*W[s,k] for k in K)/sum(W[s,k] for k in K)-rs[s]) for s in SECT)
    print(t,an,'total par secteurs',round(100*tot_s,2),'par tailles',round(100*tot_k,2),'publié',AITS['FR','GE10',t][an],'écart max sur marge secteur',round(100*ec,2),'it',n)
    return P
P={t:croise(t) for t in('ANY','GE2','GE3')}; P25=croise('ANY','2025')
# fourchettes : réglées sur le test le plus dur, les 14 cases françaises que l'Insee laisse visibles (90e centile des écarts en logit : 13 cases sur 14),
# et jamais plus étroites que le 90e centile de l'ensemble des 136 cases, par classe de taille
import valide_marges as vm
RES={k:[abs(x) for x in vm.E[k]] for k in K}
for (s,k),v in vm.VFR.items(): RES['10-49' if k in('10-19','20-49') else k].append(abs(logit(v)-logit(vm.PFR[s,k])))
c90=lambda l: sorted(l)[math.ceil(.9*len(l))-1]; RFR=[abs(logit(v)-logit(vm.PFR[q])) for q,v in vm.VFR.items()]
DEMI={k:max(c90(RES[k]),c90(RFR)) for k in K}
out['couverture']={'FR':[sum(x<=max(DEMI.values())+1e-9 for x in RFR),len(RFR)],'NL':[sum(abs(x)<=DEMI[k]+1e-9 for k in K for x in vm.E[k]),sum(len(vm.E[k]) for k in K)]}; print('couverture',out['couverture'])
print('demi-largeur logit',{k:(round(v,3),len(RES[k])) for k,v in DEMI.items()})
cr={}
for s in SECT:
    for k in K:
        a,b_,c=[P[t][s,k] for t in('ANY','GE2','GE3')]; b_=min(b_,a); c=min(c,b_)
        cr[f'{s}|{k}']={'any':round(100*a,1),'bas':round(100*expit(logit(a)-DEMI[k]),1),'haut':round(100*expit(logit(a)+DEMI[k]),1),'ge2':round(100*b_,1),'ge3':round(100*c,1),'any25':round(100*P25[s,k],1),'n':W[s,k],'util':round(a*W[s,k])}
out['croise']=cr; out['demi_logit']=DEMI
# ---------- 5. France Num
FN=[d for d in csv.DictReader(open(B+'/fnum_ratios.csv',encoding='utf-8-sig',newline=''),delimiter=';')]
TF={'A - 0 salarié':'0','B - 1 à 9 salariés':'1-9','C - 10 à 49 salariés':'10-49','D - 50 à 249 salariés':'50-249','Toutes tailles':'T'}
SF={'Agriculture':'agriculture','Industrie':'industrie','Bâtiment - Construction':'construction','Commerce (détail et gros)':'commerce','Transport - Logistique':'transport','Hébergement - Restauration':'hotellerie','Nouvelles technologies - Information - Communication':'numerique','Services spécialisés - Techniques':'specialises','Services à la personne':'personne','Activités financières - Assurances':'finance','Z - Autre':'autre','Tous secteurs':'T'}
def nett(r): return 'Provence-Alpes-Côte d’Azur et Corse' if r.startswith('Provence') else r   # la source l'écrit de deux façons selon l'année
fn=collections.defaultdict(dict)
for d in FN:
    fn[d['code_unifie'],d['annee'],SF[d['secteur']],TF[d['taille']],nett(d['region'])][d['libelle_reponse']]=float(d['score'])
# effectifs réels et effectifs efficaces (Kish) des réponses individuelles 2025
eff=collections.defaultdict(lambda:[0,0.,0.])
for d in csv.DictReader(open(B+'/ia_bfn2025.csv',encoding='utf-8-sig',newline=''),delimiter=';'):
    if d['question']!='Q4_9': continue
    w=float(d['poids'])
    for s in(SF[d['secteurs_unifies']],'T'):
        for t in(TF[d['taille_etablissement']],'T'):
            for r in(nett(d['region']),'Toutes régions'):
                x=eff[s,t,r]; x[0]+=1; x[1]+=w; x[2]+=w*w
def neff(s,t,r='Toutes régions'):
    x=eff[s,t,r]; return (x[1]**2/x[2])*9655/11021 if x[0] else 0
def wilson(p,n,z=1.6449):
    if n<=0: return None,None
    c=(p+z*z/(2*n))/(1+z*z/n); h=z*math.sqrt(p*(1-p)/n+z*z/(4*n*n))/(1+z*z/n); return round(100*max(0,c-h),1),round(100*min(1,c+h),1)
fc={}
for s in SF.values():
    for t in TF.values():
        x=fn.get(('801','2026',s,t,'Toutes régions'))
        if not x: continue
        p=x['Oui']; n=neff(s,t); ok=n>=30; pay=fn.get(('810','2026',s,t,'Toutes régions'),{})
        us={c:fn.get((c,'2026',s,t,'Toutes régions'),{}).get('Oui') for c in('802','803','804','805','806','807')}
        b,h=wilson(p/100,n)
        fc[f'{s}|{t}']={'any':round(p,1),'bas':b,'haut':h,'neff':round(n),'ok':ok,'any25':round(fn[('801','2025',s,t,'Toutes régions')].get('Oui',0),1),'any24':round(fn.get(('801','2024',s,t,'Toutes régions'),{}).get('Oui',0),1),
          'payant':round(pay.get('Payantes (licences, abonnements)',0)+pay.get('Les deux',0),1),'gratuit':round(pay.get('Gratuites',0),1),'usages':{c:(round(v,1) if v is not None else None) for c,v in us.items()},
          'impact':round(sum(v for l,v in fn.get(('812','2026',s,t,'Toutes régions'),{}).items() if l in("Tout à fait d'accord","Plutôt d'accord")),1),
          'competences':{l:round(v,1) for l,v in fn.get(('809','2026',s,t,'Toutes régions'),{}).items()} if s=='T' else None,
          'depenses':{l:round(v,1) for l,v in fn.get(('811','2026',s,t,'Toutes régions'),{}).items()} if s=='T' else None}
out['francenum']=fc
reg={}
for r in sorted({nett(d['region']) for d in FN}-{'Toutes régions'}):
    o={}
    for y in('2024','2025','2026'):
        x=fn.get(('801',y,'T','T',r)); o[y]=round(x['Oui'],1) if x and 'Oui' in x else None
    o['neff']=round(neff('T','T',r)); o['bas'],o['haut']=wilson(o['2026']/100,o['neff'])
    p=fn.get(('810','2026','T','T',r),{}); o['payant']=round(p.get('Payantes (licences, abonnements)',0)+p.get('Les deux',0),1)
    o['tailles']={t:(round(fn[('801','2026','T',t,r)]['Oui'],1),round(neff('T',t,r))) for t in('0','1-9','10-49','50-249') if ('801','2026','T',t,r) in fn}
    o['secteurs']={s:(round(fn[('801','2026',s,'T',r)]['Oui'],1),round(neff(s,'T',r))) for s in SF.values() if s!='T' and ('801','2026',s,'T',r) in fn}
    reg[r]=o
out['regions']=reg
# ---------- 6. freins, envie, acquisition
def table(f,dim,geo,unit,row='sizeclas',an='2026'):
    D=collections.defaultdict(dict)
    for d in estat(f,geo=geo,unit=unit,TIME_PERIOD=an):
        if val(d) is not None: D[d[row]][d[dim]]=val(d)
    return D
out['freins']={g_:{'taille':table('isoc_e_airnus.csv','reason',g_,'PC_ENT_AI_EC'),'taille_ent':table('isoc_e_airnus.csv','reason',g_,'PC_ENT'),'secteur':table('isoc_e_airnun.csv','reason',g_,'PC_ENT_AI_EC','nace_r2_1'),'secteur_ent':table('isoc_e_airnun.csv','reason',g_,'PC_ENT','nace_r2_1')} for g_ in('FR','EU27_2020','DE','DK','NL')}
out['acquisition']={g_:{'taille':table('isoc_e_aias.csv','acqn',g_,'PC_ENT_AI_TANY'),'secteur':table('isoc_e_aian.csv','acqn',g_,'PC_ENT_AI_TANY','nace_r2_1'),'modif':table('isoc_e_aims.csv','acqn',g_,'PC_ENT_AI_TANY')} for g_ in('FR','EU27_2020')}
# ---------- 7. retard : quand un pays a-t-il franchi le niveau français de 2026 ?
def franchit(serie,niveau):
    """année décimale (interpolation linéaire entre deux enquêtes consécutives) du dernier passage au-dessus du niveau ; None si pas encore ; 'avant' si déjà au-dessus en 2021"""
    pts=[(int(a),v) for a,v in serie.items() if v is not None]
    if not pts or pts[-1][1]<niveau: return None
    x=None
    for (a0,v0),(a1,v1) in zip(pts,pts[1:]):
        if v0<niveau<=v1: x=a0+(niveau-v0)/(v1-v0)*(a1-a0)
    return x if x is not None else 'avant'
out['retard']={k:{g_:franchit(out['series'][g_][k],AITS['FR',k,'ANY']['2026']) for g_ in ['EU27_2020']+CEE if g_!='FR'} for k in ['GE10']+K}
# ---------- 8. effet de structure entre la France et d'autres pays (par secteur)
def deco(geo):
    ss=[s for s in SECT if s!='M' and AITN[geo,s,'ANY'].get('2026') is not None and AITN['FR',s,'ANY'].get('2026') is not None]
    WF={s:sum(W[s,k] for k in K) for s in ss}; WG={s:[n_ent(geo,s,k) for k in K] for s in ss}
    ss=[s for s in ss if None not in WG[s]]
    tf=sum(WF[s] for s in ss); tg=sum(sum(WG[s]) for s in ss); comp=str=0
    for s in ss:
        a,b_=WF[s]/tf,sum(WG[s])/tg; pf,pg=AITN['FR',s,'ANY']['2026'],AITN[geo,s,'ANY']['2026']
        comp+=(a+b_)/2*(pf-pg); str+=(a-b_)*(pf+pg)/2
    return {'comportement':round(comp,1),'structure':round(str,1),'secteurs':len(ss),'ecart_publie':round(AITS['FR','GE10','ANY']['2026']-AITS[geo,'GE10','ANY']['2026'],1)}
out['deco']={g_:deco(g_) for g_ in('EU27_2020','DE','DK','NL','BE','ES','IT','SE','FI')}
# ---------- 9. horloge : avance ou retard de chaque secteur et de chaque taille sur la moyenne nationale de 2026, en mois
def mois(serie,ref):
    """avance (+) : mois écoulés depuis que la série a franchi la moyenne nationale de 2026 ; retard (-) : mois écoulés depuis que la moyenne nationale a franchi le niveau de la série en 2026"""
    a,b=serie['2026'],ref['2026']
    if a is None: return None
    x=franchit(serie,b) if a>=b else franchit(ref,a)
    return None if not isinstance(x,float) else round(12*(2026-x) if a>=b else -12*(2026-x),1)
REF=out['series']['FR']['GE10']
out['horloge']={'secteurs':{s:mois(out['serie_secteur']['FR'][s],REF) for s in list(SECT)+['C','G']},'tailles':{k:mois(out['series']['FR'][k],REF) for k in K},'pays':{g_:mois(out['series'][g_]['GE10'],REF) for g_ in ['EU27_2020']+CEE if g_!='FR'}}
U=sum(v['util'] for v in cr.values()); NN=sum(v['n'] for v in cr.values())
out['repartition']={'utilisatrices':U,'entreprises':NN,'par_taille':{k:round(100*sum(v['util'] for c,v in cr.items() if c.endswith('|'+k))/U,1) for k in K},
 'par_secteur':{s:round(100*sum(v['util'] for c,v in cr.items() if c.startswith(s+'|'))/U,1) for s in SECT},'poids_taille':{k:round(100*sum(v['n'] for c,v in cr.items() if c.endswith('|'+k))/NN,1) for k in K},
 'poids_secteur':{s:round(100*sum(v['n'] for c,v in cr.items() if c.startswith(s+'|'))/NN,1) for s in SECT}}
out['francenum_serie']={t:{y:(round(fn[('801',y,'T',t,'Toutes régions')]['Oui'],1) if 'Oui' in fn.get(('801',y,'T',t,'Toutes régions'),{}) else None) for y in('2023','2024','2025','2026')} for t in TF.values()}
out['validation']={'nl':len(sum(vm.E.values(),[])),'fr':len(vm.VFR),'insee_cases':len(vm.WFR)}
json.dump(out,open(SORTIE+'/donnees.json','w',encoding='utf-8'),ensure_ascii=False,indent=1)
if __name__=='__main__':
    print('\ncroisement 2026'); 
    for s in SECT: print(s.ljust(9),AITN['FR',s,'ANY'].get('2026'),[tuple(cr[f'{s}|{k}'][x] for x in('any','bas','haut','ge2','ge3','any25','n')) for k in K])
    print('\nséries'); [print(g_,v['GE10'],v['10-49']['2026'],v['50-249']['2026'],v['GE250']['2026']) for g_,v in out['series'].items()]
    print('rang',out['rang_fr']); print('retard',json.dumps(out['retard'],indent=0)[:3500]); print('deco',out['deco'])
    print('regions'); [print(r,{k:v for k,v in o.items() if k!='secteurs'}) for r,o in reg.items()]
