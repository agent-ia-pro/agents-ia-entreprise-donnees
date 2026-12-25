import json,sys,collections,statistics as st
from lib import *
ai={'2026':('86367NED','AIGebruikt_82'),'2025':('86119NED','AIGebruikt_53'),'2024':('86074NED','AIGebruikt_49'),'2023':('85735NED','AIGebruikt_67')}
TK={'WP19090':'10-49','WP19097':'50-249','WP19107':'GE250','WP19088':'GE10'}
K=['10-49','50-249','GE250']
sbs25=JStat('sbs25_ent.json'); sbs24=JStat('sbs_nlfr24.json')
def cnt(geo,naces,y):
    o={}
    for k,parts in {'10-49':('10-19','20-49'),'50-249':('50-249',),'GE250':('GE250',)}.items():
        t=0
        for n in naces:
            for z in parts:
                v=sbs25.get(nace_r2_1=n,size_emp=z,geo=geo,time='2025') if y=='2026' else sbs24.get(nace_r2=n,size_emp=z,geo=geo,time='2023' if y=='2023' else '2024')
                if v is None: return None
                t+=v
        o[k]=t
    return o
MAP26={'C':['C'],'D-E':['D','E'],'F':['F'],'G':['G'],'H':['H'],'I':['I'],'J ':['J'],'K':['K'],'L':[],'M ':['M'],'N ':['N'],'O ':['O'],'R ':['R']}
MAP08={'C ':['C'],'D-E':['D','E'],'F':['F'],'G ':['G'],'H':['H'],'I ':['I'],'J ':['J'],'M ':['M'],'N ':['N'],'Q ':['Q'],'L ':['L']}
def charge(y):
    i,k=ai[y]; D=json.load(open(f'{B}/nl_{i}_data.json',encoding='utf-8'))['value']; S={x['Key']:x['Title'] for x in json.load(open(f'{B}/nl_{i}_s.json',encoding='utf-8'))['value']}
    sk=[c for c in D[0] if c.startswith('BedrijfstakkenB')][0]
    return {(S[d[sk]],TK[d['Bedrijfsgrootte']]):d[k] for d in D}
def cas(y):
    V=charge(y); M=MAP26 if y=='2026' else MAP08; W={};R={}
    for (s,k),v in V.items():
        if k!='GE10' or v is None: continue
        for p,n in M.items():
            if s.startswith(p) and n and not (p=='C' and not s.startswith('C I')) and not s.startswith(('C-','G-I','M-N','J-K','N-O')):
                c=cnt('NL',n,y)
                if c and s!='ICT-sector':
                    R[s]=v/100
                    for q in K: W[s,q]=c[q]
    return V,W,R
if __name__=='__main__':
    tous=[]
    for y in ai:
        V,W,R=cas(y); print('\n',y,'secteurs',len(R),{k:sum(W[s,k] for s in R) for k in K})
        # marges taille recalculées sur les secteurs retenus (cohérentes) à partir des cases vraies, sinon publiées
        rk={}
        for k in K:
            ok=[s for s in R if V[s,k] is not None]
            rk[k]=sum(W[s,k]*V[s,k] for s in ok)/sum(W[s,k] for s in ok)/100
        tk=[k for k in K if (next(iter([x for x in V if x[0].startswith(('C-','Totaal'))]))[0],k) in V]
        nom=[x[0] for x in V if x[0].startswith(('C-O','Totaal'))][0]
        print('marges publiées',[V[nom,k] for k in K],'recalculées',[round(100*rk[k],1) for k in K])
        for s in list(R):   # marge secteur : publiée (arrondie à l'entier)
            pass
        P,a,b,n=cale(W,R,rk)
        for s in R:
            l=[]
            for k in K:
                if V[s,k] is not None:
                    e=100*P[s,k]-V[s,k]; tous.append((y,s,k,V[s,k],100*P[s,k],e)); l.append(f"{V[s,k]:3d}|{100*P[s,k]:5.1f}")
                else: l.append('   .     ')
            print('  ',s[:36].ljust(37),'  '.join(l))
        e=[abs(x[5]) for x in tous if x[0]==y]; print('   MAE',round(st.mean(e),2),'max',round(max(e),1),'n',len(e),'it',n)
    for k in K:
        e=[x[5] for x in tous if x[2]==k]; print(k,'biais',round(st.mean(e),2),'MAE',round(st.mean(map(abs,e)),2),'RMSE',round(math.sqrt(st.mean(x*x for x in e)),2),'p90',sorted(map(abs,e))[int(.9*len(e))],len(e))
    # comparaison à la solution naïve : prendre le taux du secteur, ou celui de la taille
    for nm,f in (('taux du secteur seul',lambda y,s,k:cache[y][2][s]*100),('taux de la taille seul',lambda y,s,k:cache[y][3][k])):
        cache={}
        for y in ai:
            V,W,R=cas(y); nom=[x[0] for x in V if x[0].startswith(('C-O','Totaal'))][0]; cache[y]=(V,W,R,{k:V[nom,k] for k in K})
        print(nm,'MAE',round(st.mean(abs(f(y,s,k)-v) for y,s,k,v,p,e in tous),2))
    print('ENSEMBLE',len(tous),'MAE',round(st.mean(abs(x[5]) for x in tous),2))
