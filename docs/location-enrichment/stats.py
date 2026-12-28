# Climate figures, storms and fetch of each site -> stats.json. stats.py <cc/loc> ...
# Needs in $ENRICH_WORK: frames.json, pw/ (power.py), ib.csv (IBTrACS since 1980) and land10.json (Natural Earth 10 m land).
import json,csv,math,numpy as np
from common import *
from shapely.geometry import shape,LineString,Point,box
from shapely.strtree import STRtree
F=json.load(open('frames.json'))
G=[]
for f in json.load(open('land10.json'))['features']:
    g=shape(f['geometry']); G+=list(getattr(g,'geoms',[g]))
T=STRtree(G)
def sea_pts(s):
    a,b,cc,d=F[s]; P=[]
    for i in range(5):
        for j in range(5):
            p=Point(b+(d-b)*(j+.5)/5,a+(cc-a)*(i+.5)/5)
            if not any(G[k].contains(p) for k in T.query(p)): P.append(p)
    return P
def fetch(p,brg,maxkm=600):
    k=math.cos(math.radians(p.y)); r=math.radians(brg); e=(p.x+maxkm/111.2/k*math.sin(r),p.y+maxkm/111.2*math.cos(r)); L=LineString([(p.x,p.y),e]); m=maxkm
    for i in T.query(L):
        q=L.intersection(G[i])
        if not q.is_empty: m=min(m,p.distance(q)*1.0 and min(math.hypot((x-p.x)*k,y-p.y)*111.2 for g in getattr(q,'geoms',[q]) for x,y in g.coords))
    return m
if __name__=='__main__':
    S=named(); out=json.load(open('stats.json')) if os.path.exists('stats.json') else {}
    rd=csv.reader(open('ib.csv')); H=next(rd); next(rd); ix={h:i for i,h in enumerate(H)}
    rows=[r for r in rd]
    la=np.array([float(r[ix['LAT']]) for r in rows]); lo=np.array([float(r[ix['LON']]) for r in rows]); lo=np.where(lo>180,lo-360,lo)
    def num(x):
        try: return float(x)
        except ValueError: return 0
    w=np.array([max(num(r[ix['USA_WIND']]),num(r[ix['WMO_WIND']])) for r in rows]); sid=[r[0] for r in rows]; nm=[r[ix['NAME']]+' '+r[ix['SEASON']] for r in rows]
    for s in S:
        a,b,c_,d_=F[s]; y,x=(a+c_)/2,(b+d_)/2; d=111.2*np.hypot(la-y,(lo-x)*math.cos(math.radians(y))); I=np.where((d<150)&(w>=64))[0]; h={}
        for i in I:
            if w[i]>h.get(sid[i],(0,''))[0]: h[sid[i]]=(float(w[i]),nm[i])
        D=json.load(open('pw/'+s.replace('/','_')+'.json'))['properties']['parameter']; A={k:np.array(list(v.values())) for k,v in D.items()}; ok=np.all([v>-900 for v in A.values()],0); A={k:v[ok] for k,v in A.items()}
        tm=(A['T2M_MAX']+A['T2M_MIN'])/2; W=A['WS10M_MAX']; R=A['PRECTOTCORR']; q=lambda v,p:float(np.percentile(v,p)) if len(v) else None
        sn=(tm<=1)&(R>=1); st=W>=q(W,98); yrs=len(tm)/365.25
        P=sea_pts(s)
        fe=[max([fetch(p,i*22.5) for p in P] or [0]) for i in range(16)]
        sec=lambda m:np.bincount((np.round(A['WD10M'][m]/22.5).astype(int))%16,minlength=16).tolist()
        clear=R<.1; hr=R>=max(20,q(R,99)); lr=(R>=1)&(R<10); hum=(A['RH2M']>=q(A['RH2M'],95))&(W<q(W,50)); 
        out[s]=dict(lat=y,lon=x,yrs=yrs,tmin=float(A['T2M_MIN'].min()),tmax=float(A['T2M_MAX'].max()),w50=q(W,50),w98=q(W,98),w99=q(W,99),wmax=float(W.max()),r99=q(R,99),rmax=float(R.max()),r25=float((R>=25).sum()/yrs),snow=float(sn.sum()/yrs),snowp95=q(R[sn],95),
          storms=sorted(h.values(),reverse=True),fetch=fe,sea=len(P),dirs=dict(all=sec(W>0),strong=sec(st),rain=sec(R>=5) if (R>=5).any() else sec(W>0),snow=sec(sn),calm=sec(hum)),
          T=dict(clearsky=[q(tm[clear],2),q(tm[clear],98)],cloudy=[q(tm,2),q(tm,98)],foggy=[q(tm[hum],5),q(tm[hum],95)],lightrain=[q(tm[lr],5),q(tm[lr],95)],heavyrain=[q(tm[hr],5),q(tm[hr],95)] if hr.any() else None,snow=[q(tm[sn],5),1.0] if sn.any() else None,wind=[q(tm[st],5),q(tm[st],95)]))
        o=out[s]; print(f"{s:18} T {o['tmin']:5.1f}..{o['tmax']:4.1f} wind50 {o['w50']:4.1f} p98 {o['w98']:4.1f} max {o['wmax']:4.1f} | rain p99 {o['r99']:5.1f} max {o['rmax']:5.0f} mm/d ≥25mm {o['r25']:4.1f}/y | snow {o['snow']:4.1f} d/y | storms≥64kt {len(o['storms']):3} top {o['storms'][:1]} | fetch max {max(fe):4.0f} km sea {len(P)}")
    json.dump(out,open('stats.json','w'))
