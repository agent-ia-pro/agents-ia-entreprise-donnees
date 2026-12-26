"""Les 136 couples (vrai, estimé) de la vérification, pour la figure de la page Méthode.
Pays-Bas : 122 cases, 2023 à 2026, chaque année estimée sans elle-même. France : les 14 cases que l'Insee laisse visibles pour 2025.
Même calcul que valide_fr.py (graine x 1) ; les écarts moyens doivent redonner 2,2 et 3,4 points."""
import json,statistics as st,warnings
warnings.filterwarnings('ignore')
import valide_nl as nl, valide_fr as fr
from lib import *
AN=('2023','2024','2025','2026'); N=[]
for y in AN:
    g,_=fr.graine([z for z in AN if z!=y])
    V,W,R=nl.cas(y); rk={k:sum(W[s,k]*V[s,k] for s in R if V[s,k] is not None)/sum(W[s,k] for s in R if V[s,k] is not None)/100 for k in nl.K}
    cs={s:next((v for k,v in fr.SNL.items() if s.startswith(k)),None) for s in R}
    P,_,_,_=cale(W,R,rk,{(s,k):g.get((cs[s],k),0) for s in R for k in nl.K},it=400,tol=1e-7)
    N+=[[round(V[s,k],1),round(100*P[s,k],1),y,k] for s in R for k in nl.K if V[s,k] is not None]
W,R,rk,V,D=fr.marges(); g,_=fr.graine()
G={(s,k):g.get(('G' if s in('G46','G47') else s,'10-49' if k in('10-19','20-49') else k),0) for s,k in W}
P,_,_,_=cale(W,R,rk,G,it=400,tol=1e-7)
F=[[round(100*V[s,k],1),round(100*P[s,k],1),s,k] for s,k in V]
mae=lambda L:round(st.mean(abs(a-b) for a,b,*_ in L),2)
print('NL',len(N),mae(N),'| FR',len(F),mae(F),'max',max(abs(a-b) for a,b,*_ in F)); print(F)
assert (len(N),len(F))==(122,14) and abs(mae(N)-2.24)<.02 and abs(mae(F)-3.36)<.02
json.dump({'nl':N,'fr':F},open('../sortie/paires.json','w',encoding='utf8'))
