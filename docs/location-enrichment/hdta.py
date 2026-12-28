# Plans the dense traffic (scenario=hdta) that brings a site to the thirty_percent column of docs/harbour-traffic.csv.
# hdta.py <cc/loc> ...  writes hdta.json in $ENRICH_WORK. Then hdta_apply.py, hdta_trips.py, hdta_space.py, count.py.
import sys,os,re,csv,json,math,sqlite3,uuid,random,zlib,collections,time
from common import *
from route import one_,load
from check import model
import numpy as np
from scipy import ndimage as nd
from shapely.geometry import LineString
from shapely import contains_xy,prepare,distance,points
from multiprocessing import Pool
T={r['location']:int(r['thirty_percent']) for r in csv.DictReader(open(ROOT+'/docs/harbour-traffic.csv'))}
MINSEP=700
COL={'container':'#8B4500','generalcargo':'#2F4F4F','bulkcarrier':'#556B2F','tanker':'#B22222'}
def present(s):
    n=0
    for b,st,ty in sqlite3.connect(f'file:{R}simulation/{s}/vessel.s3db?mode=ro',uri=True).execute("select behavior,settings,type from vessels where enabled=1 and name not like 'HD %'"):
        t=re.search(r'scenario=(\S+)',st or ''); b=b or ''
        if not b or 'NavalFleet' in b or (t and 'hdta' not in t[1].split(',')): continue
        q=re.search(r'count=(\d+)',st or ''); n+=int(q[1]) if q else 1
    return n
def trip(f): return [(float(r['x']),float(r['y']),float(r.get('sog') or 0)) for r in csv.DictReader(open(f)) if r.get('x')]
def do(s):
    cfg,land,sea,lanes=load(s); u=float(cfg['map.unit.metres.x']); W,H=[float(v) for v in cfg['map.bounds'].split(',')][2:]
    p0=present(s); need=T[s]-p0; D=R+f'simulation/{s}/trip/'; new={}; rows=[]
    if need<=0: return s,p0,T[s],rows,new,'enough already'
    old=not os.path.exists(D+'generalcargo.1.csv'); files={}
    if old:
        files['container']=trip(D+'container-fast.csv')
        for m,v in (('generalcargo',7.0),('bulkcarrier',6.5),('tanker',6.5)):
            if s.startswith('tk/'): v=5.0
            dr=model(m)[0]; best=None
            for d in ([dr,9.0] if dr>9 else [dr]):
                q=one_(s,d*1.1,None,zlib.crc32(f'hd/{s}/{m}'.encode()))[1]
                if q:
                    q['draft']=d
                    if best is None or q['term_off']+q['sea_off']<.7*(best['term_off']+best['sea_off']): best=q
            if best: new[f'hdta.{m}.csv']=dict(pts=best['pts'],v=v/u,turn=best['turn'],draft=best['draft'] if best['draft']<dr else None); files[m]=[(x,y,v/u) for x,y in best['pts']]
        fn={m:'container-fast.csv' if m=='container' else f'hdta.{m}.csv' for m in files}
    else:
        fn={m:f'{m}.1.csv' for m in COL}; files={m:trip(D+f) for m,f in fn.items()}
    dr_of={}
    for st, in sqlite3.connect(f'file:{R}simulation/{s}/vessel.s3db?mode=ro',uri=True).execute('select settings from vessels'):
        a,b=re.search(r'/trip/(\S+)',st or ''),re.search(r'draft=([\d.]+)',st or '')
        if a and b: dr_of[a[1]]=float(b[1])
    for f,q in new.items():
        if q['draft']: dr_of[f]=q['draft']
    km={m:sum(math.dist(a[:2],b[:2]) for a,b in zip(P,P[1:]))*u for m,P in files.items()}; sec={m:sum(math.dist(a[:2],b[:2])/a[2] for a,b in zip(P,P[1:])) for m,P in files.items()}
    cap=int(max(km.values())/MINSEP) if True else 0
    craft=min(25,round(.12*need)); mer=min(round(.6*need),cap); anch=need-craft-mer
    wt={'container':.4,'generalcargo':.25,'bulkcarrier':.2,'tanker':.15}; wt={m:wt[m] for m in files}; tw=sum(wt.values()); n={m:int(mer*w/tw) for m,w in wt.items()}
    for m in sorted(wt,key=lambda m:-wt[m]):
        if sum(n.values())<mer: n[m]+=1
    # quiet water: clear of lanes, zones and every trip
    N=400; g=max(W,H)/N; nx,ny=int(W/g),int(H/g); X,Y=np.meshgrid((np.arange(nx)+.5)*g,(np.arange(ny)+.5)*g)
    def mk(p): prepare(p); return contains_xy(p,X,Y)
    wat=~mk(land.buffer(25/u)); ed=max(1,math.ceil(100/u/g)); 
    lines=[LineString([p[:2] for p in P]) for P in files.values()]
    for f in os.listdir(D):
        P=trip(D+f)
        if len(P)>1: lines.append(LineString([p[:2] for p in P]))
    from shapely.ops import unary_union
    L=unary_union(lines); dist=distance(points(X,Y),L)*u; bad=wat&(dist<220)
    pref=np.ones(X.shape)
    for nme,t,p,d,st in sea:
        if t in(303000,305000,310000,311000,314000,315000,302000): bad|=mk(p.buffer(60/u))&wat
        if t==312000: pref[mk(p)]=3
        if t==301000: pref=np.where(mk(p)&(pref==1),2,pref)
    dm=np.full(X.shape,1e4)
    for nme,t,p,d,st in sea:
        if t<200000: q=re.search(r'depth_max=([\d.]+)',st); dm[mk(p)]=float(q[1]) if q else 1e4 if d>=20 else d
    lb,k_=nd.label(wat); sz=np.bincount(lb[lb>0]) if k_ else [0]; main=lb==int(np.argmax(sz)); er=nd.binary_erosion(main); lb,k_=nd.label(er); sz=np.bincount(lb[lb>0]); main=lb==int(np.argmax(sz))   # reachable water only
    good=wat&main&~bad; good[:ed]=good[-ed:]=False; good[:,:ed]=good[:,-ed:]=False; free=wat&~good
    I=lambda a:np.pad(a.astype(float),((1,0),(1,0))).cumsum(0).cumsum(1); used=np.zeros(X.shape,bool); used0=used
    # anchored: rectangles with no bad water inside
    def rects(total,area_each,lev):
        out=[]; left=total; nonlocal used; ok_=good&(dm>=lev); nogo=wat&~ok_
        while left>0 and len(out)<8:
            A,B,C=I(ok_&~used),I(nogo|used),I(ok_*pref); best=None
            for side in (3500,2500,1800,1200,800,500,300,160):
                k=max(2,round(side/u/g)); 
                if k>=min(nx,ny): continue
                S=lambda Q:Q[k:,k:]-Q[:-k,k:]-Q[k:,:-k]+Q[:-k,:-k]
                a,b,c=S(A),S(B),S(C); ar=a*(g*u)**2; ok=(b<=.02*a)&(a>=.15*k*k)
                if not ok.any(): continue
                sc=np.where(ok,np.minimum(ar/area_each,left)*(c/np.maximum(a,1))**.5,-1); j=sc.argmax(); v=sc.flat[j]
                if v>=1 and (best is None or v>best[0]*1.02): i0,j0=divmod(j,sc.shape[1]); best=(v,i0,j0,k,ar[i0,j0])
            if best is None: break
            _,i0,j0,k,ar=best; c=max(1,min(left,int(ar/area_each))); zi=np.argwhere(ok_[i0:i0+k,j0:j0+k]); q=zi[len(zi)//2]
            out.append((c,lev,(round(j0*g,1),round(i0*g,1),round(k*g,1),round(k*g,1)),(round((j0+q[1]+.5)*g,1),round((i0+q[0]+.5)*g,1)))); used=used|False; used[i0:i0+k,j0:j0+k]=True; left-=c
        return out,left
    small=s in('be/antwerp','nl/rotterdam','de/hamburg','de/bremen')
    AR=[]; left=anch
    for each in ((90000,30000) if not small else (25000,12000)):
        for lev in (15.5,10,5.5):
            if left: q,left=rects(left,each,lev); AR+=q
    for each in (30000,12000):
        if left: q,left=rects(left,each,0); AR+=q
    CR=[]; cl=craft
    for lev in (6.1,0):
        if cl: q,cl=rects(cl,40000,lev); CR+=q
    if cl and CR: CR[0]=(CR[0][0]+cl,*CR[0][1:]); cl=0
    # what cannot lie still goes back to the routes, a little closer together
    extra=left+cl; 
    for i in range(extra): n[list(wt)[i%len(wt)]]+=1
    k=0; M=[m for m in wt if n[m]]
    for m in M:
        sp=sec[m]/n[m]; hs=sp*(k+.5)/len(M); k+=1; f=fn[m]; dd=f' draft={dr_of[f]:g}' if f in dr_of else ''; P=files[m]
        rows.append((f'HD {m.title()}','motion=maritime.behavior.vessels.ContainerShip',(P[0][0],P[0][1]),f'ship.model=$(CONFIG)/vehicle/ship/{m}.yaml pathfile=$(DB)/simulation/{s}/trip/{f} loop=true color={COL[m]} scenario=hdta count={n[m]} spacing={sp:.0f} headstart={hs:.0f}{dd}'))
    ty=['generalcargo','container','bulkcarrier','tanker']
    for i,(c,lv,z,q) in enumerate(AR):
        parts=[c] if c<4 or small else [c-c//2-c//4,c//2,c//4]
        for j,pn in enumerate(x for x in parts if x):
            m='generalcargo' if small or lv<10 else ty[(i+j)%4]; dd='' if lv>15 or (m=='generalcargo' and lv>=10) else ' draft=9' if lv==10 else ' draft=5'
            rows.append((f'HD Anchored {i+1}{"abc"[j]}','motion=maritime.behavior.vessels.AnchoredVessel',q,f'ship.model=$(CONFIG)/vehicle/ship/{m}.yaml zone={",".join(f"{v:g}" for v in z)} count={pn} color=#8B4500 scenario=hdta{dd}'))
    for i,(c,lv,z,q) in enumerate(CR): rows.append((f'HD Harbour craft {i+1}','motion=cos.behavior.motion.BrownianMotionBehavior',q,f'ship.model=$(CONFIG)/vehicle/ship/harbourcraft.yaml entropy=10 zone={",".join(f"{v:g}" for v in z)} count={c} color=#FFF000 scenario=hdta{"" if lv else " draft=3"}'))
    sepkm=max(km.values())/max(1,sum(n.values()))
    return s,p0,T[s],rows,new,f'routes {sum(n.values())} anchored {sum(a[0] for a in AR)} craft {sum(a[0] for a in CR)} shallow anchored {sum(a[0] for a in AR if a[1]==0)} sep {sepkm:.0f} m'
if __name__=='__main__':
    t0=time.time(); L=named(); out=[]
    with Pool(12) as p:
        for r in p.imap_unordered(do,L): out.append(r); print(f'{r[0]:18} now {r[1]:3} target {r[2]:3} | {r[5]}',flush=True)
    try: O={r[0]:r for r in json.load(open('hdta.json'))}
    except Exception: O={}
    O.update({r[0]:r for r in out}); json.dump(list(O.values()),open('hdta.json','w'),default=float); print(round(time.time()-t0),'s')
