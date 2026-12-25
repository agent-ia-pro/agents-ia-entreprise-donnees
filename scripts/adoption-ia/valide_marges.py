import statistics as st
from lib import *
import valide_nl as nl, valide_fr as fr, json
Y=('2023','2024','2025','2026')
def rk_(V,W,R): return {k:sum(W[s,k]*V[s,k] for s in R if V[s,k] is not None)/sum(W[s,k] for s in R if V[s,k] is not None)/100 for k in nl.K}
E={k:[] for k in nl.K}
for y in Y:
    g,_=fr.graine([z for z in Y if z!=y]); V,W,R=nl.cas(y); cs={s:next((v for k,v in fr.SNL.items() if s.startswith(k)),None) for s in R}
    P,_,_,_=cale(W,R,rk_(V,W,R),{(s,k):g.get((cs[s],k),0) for s in R for k in nl.K},it=400,tol=1e-7)
    for s in R:
        for k in nl.K:
            if V[s,k] is not None: E[k].append(logit(min(max(V[s,k]/100,.01),.99))-logit(P[s,k]))
q=lambda l,p:sorted(map(abs,l))[min(len(l)-1,int(math.ceil(p*len(l)))-1)]
for k in nl.K: print(k,len(E[k]),'sd',round(st.pstdev(E[k]),3),'q80',round(q(E[k],.8),2),'q90',round(q(E[k],.9),2),'q95',round(q(E[k],.95),2))
W,R,rk,V,D=fr.marges(); VFR,WFR=V,W; g,_=fr.graine(); G={(s,k):g.get(('G' if s in('G46','G47') else s,'10-49' if k in('10-19','20-49') else k),0) for s,k in W}
P,_,_,_=cale(W,R,rk,G,it=400,tol=1e-7); PFR=P
print('FR',[(s,k,round(logit(V[s,k])-logit(P[s,k]),2)) for s,k in V])
# deux technologies ou plus, trois ou plus : croisement néerlandais 2023 et 2024
for y,(i,c2,c3) in {'2024':('86074NED','GebruiktTweeOfMeerAITechnologieen_81','GebruiktDrieOfMeerAITechnologieen_82'),'2023':('85735NED','GebruiktTweeOfMeerAITechnologieen_97','GebruiktDrieOfMeerAITechnologieen_98')}.items():
    for c in(c2,c3):
        old=nl.ai[y]; nl.ai[y]=(i,c); V,W,R=nl.cas(y); nl.ai[y]=old
        R={s:max(v,.004) for s,v in R.items()}; r=rk_(V,W,R)
        cs={s:next((v for k,v in fr.SNL.items() if s.startswith(k)),None) for s in R}
        for nm,gg in(('sans graine',{}),('graine',{(s,k):g.get((cs[s],k),0) for s in R for k in nl.K})):
            P,_,_,_=cale(W,R,r,gg,it=400,tol=1e-7); e=[abs(100*P[s,k]-V[s,k]) for s in R for k in nl.K if V[s,k] is not None]
            print(y,c[8:14],nm,'MAE',round(st.mean(e),2),'max',round(max(e),1),len(e))
