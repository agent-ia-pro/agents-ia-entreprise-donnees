import openpyxl,warnings,statistics as st
warnings.filterwarnings('ignore')
from lib import *
import valide_nl as nl
def insee():
    ws=[w for w in openpyxl.load_workbook(B+'/TICE_2025_table5.xlsx',data_only=True).worksheets if 'able5' in w.title][0]
    rows=list(ws.iter_rows(values_only=True)); h=next(i for i,r in enumerate(rows) if r[0]=='Activité économique')
    c=[i for i,x in enumerate(rows[h-1]) if x and 'au moins une des technologies d' in str(x) and 'intelligence' in str(x)][0]
    T={'Total':'T','Moins de 20 personnes occupées':'10-19','De 20 à 49 personnes occupées':'20-49','De 50 à 249 personnes occupées':'50-249','250 ou plus personnes occupées':'GE250'}
    D={}
    for r in rows[h+1:]:
        if r[1] in T: D[r[0],T[r[1]]]=(r[2],r[c])
    return D
CODE={'Industrie man':'C','Energie':'D_E','Construction':'F','Commerce de gros':'G46','Commerce de dét':'G47','Transports':'H','Hébergement':'I','Information':'J','Activités immo':'L','Activités spé':'M','Activités de serv':'N'}
def code(a): return next((v for k,v in CODE.items() if a.startswith(k)),None)
K4=['10-19','20-49','50-249','GE250']
def marges():
    D=insee(); W={};R={};V={};rk={}
    for (a,t),(n,x) in D.items():
        c=code(a)
        if a=='Total' and t!='T': rk[t]=x/n
        if not c: continue
        if t=='T': R[c]=x/n
        else:
            W[c,t]=n
            if isinstance(x,(int,float)): V[c,t]=x/n
    return W,R,rk,V,D
# graine : écart logit moyen (vérité - modèle) observé aux Pays-Bas, par secteur et taille
SNL={'C I':'C','D-E':'D_E','F ':'F','G H':'G','H ':'H','I H':'I','J I':'J','J U':'J','K I':'J','M S':'M','N S':'M','N V':'N','O V':'N','M V':'L','Q ':'Q','R ':'Q'}
def graine(annees=('2023','2024','2025','2026'),retrait=1.0):
    ac={}
    for y in annees:
        V,W,R=nl.cas(y); rk={k:sum(W[s,k]*V[s,k] for s in R if V[s,k] is not None)/sum(W[s,k] for s in R if V[s,k] is not None)/100 for k in nl.K}
        P,_,_,_=cale(W,R,rk)
        for s in R:
            c=next((v for k,v in SNL.items() if s.startswith(k)),None)
            for k in nl.K:
                v=V[s,k]
                if v is None or c is None: continue
                v=min(max(v/100,.02),.98); ac.setdefault((c,k),[]).append(logit(v)-logit(P[s,k]))
    return {q:retrait*sum(v)/len(v)*len(v)/(len(v)+1) for q,v in ac.items()},ac
if __name__=='__main__':
    # A. la graine apprise sur les autres années améliore-t-elle l'année laissée de côté ?
    for r in (0,.5,.75,1):
        E=[]
        for y in ('2023','2024','2025','2026'):
            g,_=graine([z for z in ('2023','2024','2025','2026') if z!=y],r)
            V,W,R=nl.cas(y); rk={k:sum(W[s,k]*V[s,k] for s in R if V[s,k] is not None)/sum(W[s,k] for s in R if V[s,k] is not None)/100 for k in nl.K}
            cs={s:next((v for k,v in SNL.items() if s.startswith(k)),None) for s in R}
            P,_,_,_=cale(W,R,rk,{(s,k):g.get((cs[s],k),0) for s in R for k in nl.K})
            E+=[(k,100*P[s,k]-V[s,k]) for s in R for k in nl.K if V[s,k] is not None]
        print('NL hors année, graine x',r,'MAE',round(st.mean(abs(e) for _,e in E),2),{k:round(st.mean(abs(e) for q,e in E if q==k),2) for k in nl.K},'n',len(E))
    # B. et les 14 cases visibles de l'Insee 2025 ?
    W,R,rk,V,D=marges(); print('cases visibles',len(V),'sur',len(W),'| total',sum(W.values()))
    g,ac=graine()
    for r in (0,.5,.75,1):
        G={(s,k):r*g.get(('G' if s in('G46','G47') else s,'10-49' if k in('10-19','20-49') else k),0) for s,k in W}
        P,a,b,n=cale(W,R,rk,G)
        e=[(s,k,100*V[s,k],100*P[s,k]) for s,k in V]
        print('Insee 2025, graine NL x',r,'MAE',round(st.mean(abs(x[3]-x[2]) for x in e),2),'max',round(max(abs(x[3]-x[2]) for x in e),1))
        if r in(0,.75): print('   ',[(s,k,round(v,1),round(p,1)) for s,k,v,p in e])
    print({k:(round(v,2),[round(x,2) for x in ac[k]]) for k,v in g.items()})
    tot={s:R[s]*100 for s in R}; 
    print('naïf secteur MAE',round(st.mean(abs(tot[s]-100*V[s,k]) for s,k in V),2),'naïf taille MAE',round(st.mean(abs(100*rk[k]-100*V[s,k]) for s,k in V),2))
