"""Lecture des sources brutes. Aucune valeur n'est saisie à la main ici."""
import csv, json, math, os
B=os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),'brut')
GEO={'EU27_2020','AT','BE','BG','CY','CZ','DE','DK','EE','EL','ES','FI','FR','HR','HU','IE','IT','LT','LU','LV','MT','NL','PL','PT','RO','SE','SI','SK'}
_lu={}
def estat(f, **filtre):
    """itère sur les lignes d'un CSV Eurostat filtré ; chaque fichier n'est lu qu'une fois"""
    if f not in _lu:
        with open(os.path.join(B,f),encoding='utf-8-sig',newline='') as g: _lu[f]=[d for d in csv.DictReader(g) if d['geo'] in GEO]
    for d in _lu[f]:
        if all((d[k] in v) if isinstance(v,(set,tuple,list)) else d[k]==v for k,v in filtre.items()): yield d
def val(d): 
    return float(d['OBS_VALUE']) if d['OBS_VALUE'] not in ('',':') else None
class JStat:
    def __init__(s,f):
        j=json.load(open(os.path.join(B,f),encoding='utf-8')); s.id=j['id']; s.size=j['size']; s.v=j['value']; s.st=j.get('status',{})
        s.ix=[j['dimension'][d]['category']['index'] for d in s.id]; s.lab=[j['dimension'][d]['category']['label'] for d in s.id]
    def get(s,**k):
        p=0
        for d,n,ix in zip(s.id,s.size,s.ix):
            c=k.get(d) or next(iter(ix)); 
            if c not in ix: return None
            p=p*n+ix[c]
        return s.v.get(str(p))
def logit(p): return math.log(p/(1-p))
def expit(x): return 1/(1+math.exp(-x)) if x>-700 else 0.0
def cale(W, rs, rk, graine=None, tot=None, it=4000, tol=1e-10):
    """p[s][k]=expit(g[s][k]+a[s]+b[k]) tel que les moyennes pondérées par W égalent rs (secteur) et rk (taille).
    rs, rk en proportion. Résolu par Newton alterné. Si les deux marges se contredisent (arrondis), la marge taille est la dernière ajustée."""
    S=list(rs); K=list(rk); g=graine or {}
    a={s:0.0 for s in S}; b={k:0.0 for k in K}
    # cohérence : on ramène les marges secteur au total impliqué par les tailles
    P=lambda s,k: expit(g.get((s,k),0.0)+a[s]+b[k])
    for n in range(it):
        m=0
        for s in S:
            w=[W[s,k] for k in K]; t=sum(w)
            if t<=0: continue
            p=[P(s,k) for k in K]; f=sum(x*y for x,y in zip(w,p))/t-rs[s]; d=sum(x*y*(1-y) for x,y in zip(w,p))/t
            dx=max(-1,min(1,f/max(d,1e-9))); a[s]-=dx; m=max(m,abs(dx))
        for k in K:
            w=[W[s,k] for s in S]; t=sum(w)
            p=[P(s,k) for s in S]; f=sum(x*y for x,y in zip(w,p))/t-rk[k]; d=sum(x*y*(1-y) for x,y in zip(w,p))/t
            dx=max(-1,min(1,f/max(d,1e-9))); b[k]-=dx; m=max(m,abs(dx))
        if m<tol: break
    return {(s,k):P(s,k) for s in S for k in K}, a, b, n
