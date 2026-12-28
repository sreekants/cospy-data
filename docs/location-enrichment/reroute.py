# Other merchant ships (behaviour ContainerShip, not the own ship): closed sea-terminal-sea trips by draught, varied per ship by a seed.
# reroute.py <cc/loc> ...  writes reroute.json in $ENRICH_WORK; reroute_apply.py installs it. Run it ONCE per site, on the original trips:
# the ends of the present trips tell it where each ship comes from. With --from-sites every ship uses the sea and terminal points
# of sites.json instead; that can be repeated, and corrects trips whose old sea end was upriver or inside a bay. BERGE ODEL starts at the berth (as at Singapore).
import sys,os,re,csv,json,math,sqlite3,zlib,time
from common import *
from route import one_
from check import model
from multiprocessing import Pool
SHALLOW={'id/surabaya','my/portklang','my/tanjungpelepas'}     # map depths far below the dredged channels
def jobs(L):
    for s in L:
        c=sqlite3.connect(f'file:{R}simulation/{s}/vessel.s3db?mode=ro',uri=True); cfg=dict(sqlite3.connect(f'file:{R}map/{s}/land.s3db?mode=ro',uri=True).execute('select name,value from configs')); u=float(cfg['map.unit.metres.x']); W,H=[float(v) for v in cfg['map.bounds'].split(',')][2:]
        for vid,n,st in c.execute("select id,name,settings from vessels where behavior like '%ContainerShip' and imo!='2389929' and name not like 'HD %' and enabled=1 and settings like '%pathfile=%'"):
            f=re.search(r'pathfile=(\S+)',st)[1].replace('$(DB)',R.rstrip('/')); P=[(float(r['x']),float(r['y']),float(r['sog'])) for r in csv.DictReader(open(f)) if r.get('x')]
            m=re.search(r'vehicle/ship/(\w+)',st)[1]; yield s,vid,n,f,P,m,u,W,H
def do(j):
    s,vid,n,f,P,m,u,W,H=j; dr,_=model(m); e=lambda p:min(p[0],p[1],W-p[0],H-p[1]); seed=zlib.crc32(f'{s}/{n}'.encode())
    odel=n=='BERGE ODEL'; a,b=(P[0][:2],P[-1][:2]) if e(P[0])<=e(P[-1]) else (P[-1][:2],P[0][:2]); ab=None if odel else (a,b)
    best=None
    for d in ([dr,9.0] if dr>9 else [dr]):
        q=one_(s,d*1.1,ab,seed)[1]
        if q:
            q['draft']=d; sc=q['term_off']+(0 if d==dr else 1500)+max(0,8-q['km'])*1000
            if best is None or sc<best[0]: best=(sc,q)
            if q['term_off']<1500 and q['km']>8: break
    if best is None or best[1]['term_off']>8000 or best[1]['km']<5:
        q=one_(s,1.9,ab,seed)[1] or (best and best[1])
        if q: q['draft']=min(dr,9.0); q['shallow']=1; best=(0,q)
    if best is None: return j,None
    q=best[1]; q['vid']=vid; q['vname']=n; q['file']=f; q['model']=m; q['mdraft']=dr
    lo,hi=min(p[2] for p in P),max(p[2] for p in P); k=q['turn']; pts=q['pts']; T=pts[k]
    # keep the ship's own speeds: slow within 2 km of the berth
    sog=[lo if math.dist(p,T)*u<2000 else hi for p in pts]
    start_in=odel or e(P[0])>e(P[-1])
    if start_in: pts=pts[k:-1]+pts[:k+1]; sog=sog[k:-1]+sog[:k+1]; q['turn']=len(pts)-1-k
    q['pts'],q['sog']=pts,sog; return j,q
try: LIM={s:r['shallow'] for s,r in json.load(open('routes.json')).items() if r.get('shallow')}      # sites where the own ship needed the shallow fallback (route.py)
except FileNotFoundError: LIM={}
def do2(j):     # the site's own sea and terminal points instead of the old trip's ends
    s,vid,n,f,P,m,u,W,H=j; dr,_=model(m); e=lambda p:min(p[0],p[1],W-p[0],H-p[1]); seed=zlib.crc32(f'{s}/{n}'.encode()); best=None
    for d in ([] if s in LIM else [dr,9.0] if dr>9 else [dr]):
        q=one_(s,d*1.1,None,seed)[1]
        if q:
            q['draft']=d
            if best is None or q['term_off']+q['sea_off']<.7*(best['term_off']+best['sea_off']): best=q
    if best is None or best['term_off']>8000:       # no deep water to the berth on this map: the same fallback as the own ship
        for lim in (4.9,1.9,.9)[(4.9,1.9,.9).index(LIM.get(s,4.9)):]:
            q=one_(s,lim,None,seed)[1]
            if q and q['term_off']<3500: q['draft']=min(dr,9.0); q['shallow']=lim; best=q; break
    if best is None: return None
    q=best; q.update(vid=vid,vname=n,file=f,model=m,mdraft=dr,site=s); lo,hi=min(p[2] for p in P),max(p[2] for p in P); k=q['turn']; pts=q['pts']; T=pts[k]
    sog=[lo if math.dist(p,T)*u<2000 else hi for p in pts]
    if n=='BERGE ODEL' or e(P[0])>e(P[-1]): pts=pts[k:-1]+pts[:k+1]; sog=sog[k:-1]+sog[:k+1]; q['turn']=len(pts)-1-k
    q['pts'],q['sog']=pts,sog; return q
def both(j):
    if '--from-sites' in sys.argv: q=do2(j)
    else:
        j,q=do(j)
        if q and q.get('shallow') and j[0] not in SHALLOW: q=do2(j) or q
    if q is None: return j,None
    q['site']=j[0]; return j,q
if __name__=='__main__':
    t0=time.time(); J=[j for j in jobs(named()) if not(j[2]=='BERGE ODEL' and j[0] in('om/hormuz','po/gdansk'))]; print(len(J),'ships'); out=[]
    with Pool(12) as p:
        for j,q in p.imap_unordered(both,J):
            if q is None: print('NONE',j[0],j[2]); continue
            out.append(q)
            if q['term_off']>4000 or q.get('shallow') or q['km']<8: print(f"{j[0]:18} {j[2]:28} {q['km']} km term_off {q['term_off']} draft {q['draft']} shallow {q.get('shallow',0)}")
    json.dump(out,open('reroute.json','w')); print(len(out),'done',round(time.time()-t0),'s')
