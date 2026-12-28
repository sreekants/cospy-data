# Own ship route: deep-water, lane-following, closed trip from the sea edge to the terminal and back. route.py <cc/loc> ...
# Reads sites.json (kind, sea point, terminal point, terminal name), writes routes.json in $ENRICH_WORK. Changes no scenario file.
# kind: t = sea to terminal and back, x = transit from edge to edge and back.
# VIA, AVOID, CAREFUL and the hk/hongkong and cn/guangzhou lines are hand corrections for single sites, found by looking at the plots.
import sys,os,json,math,sqlite3,csv,re,yaml
import numpy as np
from shapely.geometry import Polygon,LineString,Point
from shapely.ops import unary_union
from shapely import contains_xy,prepare
from scipy import ndimage as nd
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import dijkstra
from pyproj import Transformer
from multiprocessing import Pool
from common import *
S=json.load(open(HERE+'/sites.json')); DRAFT=12.8*1.1; SPEED=10.8
CAREFUL=('be/antwerp','dk/copenhagen','no/oslo','no/trondheim')
VIA={'om/hormuz':([(763,316),(655,186),(440,215)],[(472,298),(608,252),(700,357)]),
     'us/seattle':([(395,560),(440,690)],[]),                        # in by the southbound lane, to its end
     'ca/vancouver':([],[(790,1060),(950,1200)])}                    # out by the southeast-bound lane
EDGE_TURN=('ca/vancouver',)                                          # turns round across the separation zone at the map edge, not along it
CLR={'us/losangeles':(100,60,30)}                                    # Angels Gate is narrower than the usual clearance
ONE_CHANNEL=('cn/guangzhou','us/jacksonville')                       # the way back uses the same channel
DREDGED=('jm/kingston','pa/colon','pr/sanjuan')      # the map lacks the dredged channel: accept shallow water to reach the berth
AVOID={'jp/yokohama':['Yokohama.TSS.Northbound.3.1']}
def poly(p): return Polygon([tuple(map(float,k.split(',')[:2])) for k in p.split()]).buffer(0)
def load(s):
    l=sqlite3.connect(f'file:{R}map/{s}/land.s3db?mode=ro',uri=True); cfg=dict(l.execute('select name,value from configs'))
    m=sqlite3.connect(f'file:{R}map/{s}/sea.s3db?mode=ro',uri=True); dc=[r[1] for r in m.execute('pragma table_info(isohypses)')][6]
    land=unary_union([poly(p) for (p,) in l.execute('select path from isohypses')])
    sea=[(n,t,poly(p),d,st or '') for n,t,p,d,st in m.execute(f'select name,type,path,[{dc}],settings from isohypses')]
    y=yaml.safe_load(open(f'{R}simulation/{s}/location.yaml'))['location']; L=((y.get('sea') or {}).get('tss') or {}).get('lanes') or {}
    return cfg,land,sea,{k:float(v['safe_heading']) for k,v in L.items() if 'safe_heading' in v}
def solve(s):
    if s=='hk/hongkong':
        b=one_(s,9.0*1.1); b[1]['draft']=9.0; return b
    a=one_(s,DRAFT)
    r=a[1]
    if s in DREDGED or r is None or r['term_off']>3000 or r['sea_off']>4000 or r['km']<10:
        b=one_(s,9.0*1.1)
        q=b[1]
        if s in DREDGED or r is not None and r['term_off']>8000 and (q is None or q['term_off']>8000) or r is None and (q is None or q['term_off']>8000):
            for lim in (4.9,1.9,.9):
                c=one_(s,lim)
                if c[1] and c[1]['term_off']<3500: c[1]['draft']=9.0; c[1]['shallow']=lim; return c
        if q and (r is None or q['term_off']+q['sea_off']<.7*(r['term_off']+r['sea_off'])): q['draft']=9.0; return b
    return a
def one_(s,DRAFT,ab=None,seed=None,free=False):
    kind,la0,lo0,la1,lo1,name=S[s]
    if free: kind='f'
    cfg,land,sea,lanes=load(s)
    u=float(cfg['map.unit.metres.x']); W,H=[int(float(v)) for v in cfg['map.bounds'].split(',')][2:]
    T=Transformer.from_crs('EPSG:4326',cfg['map.crs'],always_xy=True); E0,N0=float(cfg['map.origin.easting']),float(cfg['map.origin.northing'])
    def xy(la,lo):
        e,n=T.transform(lo,la); a=((e-E0)/u,(N0-n)/u); return a
    n=500; g=max(W,H)/n; nx,ny=int(W/g),int(H/g); X,Y=np.meshgrid((np.arange(nx)+.5)*g,(np.arange(ny)+.5)*g); gm=g*u
    def mask(p): prepare(p); return contains_xy(p,X,Y)
    wat=~mask(land.buffer(.72*g)); dm=np.full(X.shape,np.nan)
    for nme,t,p,d,st in sorted((q for q in sea if q[1]<200000),key=lambda q:q[3]):
        q=re.search(r'depth_max=([\d.]+)',st); dm[mask(p)]=float(q[1]) if q else 1e4 if d>=20 else d
    deep=wat&((dm>=DRAFT)|np.isnan(dm)); nodepth=float(np.isnan(dm[wat]).mean())
    if s in CAREFUL:
        sh=unary_union([p for n_,t,p,d,st in sea if t<200000 and (float(q_[1]) if (q_:=re.search(r'depth_max=([\d.]+)',st)) else 1e4 if d>=20 else d)<DRAFT]).buffer(.6*g); deep&=~(mask(sh)&(dm<1e9))
    cost=np.ones(X.shape); lane=np.full(X.shape,np.nan)
    F={311000:20,314000:6,315000:4,312000:2.5,305000:15,302000:.7}
    for nme,t,p,d,st in sea:
        if t in F: k=mask(p); cost[k]=np.maximum(cost[k],F[t]) if F[t]>1 else np.minimum(cost[k],F[t])
        if t==303000 and nme in lanes: lane[mask(p)]=lanes[nme]
        if s in EDGE_TURN and t==305000: k=mask(p)&((X>W*.92)|(Y>H*.92)); cost[k]=1
        if nme in AVOID.get(s,()): cost[mask(p)]=30
    a,b=ab or (xy(la0,lo0),xy(la1,lo1)); best=None
    for clr in CLR.get(s,(250,150,100,60,30)):
        ok=nd.distance_transform_edt(np.pad(deep,1,constant_values=True))[1:-1,1:-1]*gm>max(clr,0.8*gm if clr>30 else 0)
        inset=max(2,math.ceil(250/gm)); ok[:inset]=ok[-inset:]=False; ok[:,:inset]=ok[:,-inset:]=False
        lab,k=nd.label(ok,np.ones((3,3)))
        for c in range(1,k+1):
            I=np.argwhere(lab==c)
            if len(I)*gm*gm<3e5: continue
            P=(I[:,::-1]+.5)*g; ln=lane[I[:,0],I[:,1]]; h0=math.degrees(math.atan2(b[1]-a[1],b[0]-a[0])); al=~(np.abs((ln-h0+180)%360-180)>85); edge=((I[:,0]<=inset+1)|(I[:,0]>=ny-inset-2)|(I[:,1]<=inset+1)|(I[:,1]>=nx-inset-2))
            if free: edge[:]=True
            if not edge.any(): continue
            da=np.where(edge&al,np.hypot(*(P-a).T),1e9); db=np.hypot(*(P-b).T)
            db=np.where(al&(edge|(kind!='x')),db,1e9)
            i,j=da.argmin(),db.argmin(); sc=(da[i]*.5+db[j])*u+(250-clr)*4
            if best is None or sc<best[0]-1: best=(sc,clr,lab==c,tuple(I[i]),tuple(I[j]),da[i]*u,db[j]*u)
    if best is None: return s,None,'no deep water route'
    sc,clr,ok,A,B,da,db=best
    dl=nd.distance_transform_edt(np.pad(deep,1,constant_values=True))[1:-1,1:-1]*gm
    cost=cost*(1+3*np.clip((500-dl)/500,0,1)); cost[dm<20.1]*=1.25
    inl=~np.isnan(lane)
    if inl.any(): cost[~inl&(nd.distance_transform_edt(~inl)*gm<4000)]*=2.5
    if seed is not None:
        z=nd.gaussian_filter(np.random.default_rng(seed).standard_normal(X.shape),max(3,500/gm)); cost=cost*(1+.35*np.clip(z/z.std(),-1.5,1.5)/1.5)
    idx=-np.ones(X.shape,int); idx[ok]=np.arange(ok.sum()); ij=np.argwhere(ok)
    def path(p,q,pen):
        r,c,v=[],[],[]
        for di in range(-2,3):
            for dj in range(-2,3):
                if (di,dj)==(0,0) or math.gcd(di,dj)!=1: continue
                t=ij+(di,dj); z=(t>=0).all(1)&(t[:,0]<ny)&(t[:,1]<nx); f=ij[z]; t=t[z]; z=ok[t[:,0],t[:,1]]
                if max(abs(di),abs(dj))==2:
                    m1=f+(int(di/2),int(dj/2)); m2=f+(int(math.copysign(1,di)),int(math.copysign(1,dj))); z&=ok[m1[:,0],m1[:,1]]&ok[m2[:,0],m2[:,1]]
                f,t=f[z],t[z]; w=(cost*pen); w=(w[f[:,0],f[:,1]]+w[t[:,0],t[:,1]])/2*math.hypot(di,dj)
                h=math.degrees(math.atan2(di,dj))%360; ln=lane[t[:,0],t[:,1]]; an=np.abs((ln-h+180)%360-180)
                w=w*np.where(np.isnan(ln),1,np.where(an<=35,.35,np.where(an<=60,1.2,np.where(an<=100,4,40))))
                r.append(idx[f[:,0],f[:,1]]); c.append(idx[t[:,0],t[:,1]]); v.append(w)
        G=coo_matrix((np.concatenate(v),(np.concatenate(r),np.concatenate(c))),shape=(len(ij),)*2).tocsr()
        d,pr=dijkstra(G,indices=idx[p],return_predecessors=True); o=[]; k=idx[q]
        while k>=0: o.append(k); k=pr[k]
        return [tuple((ij[k][::-1]+.5)*g) for k in o[::-1]]
    def via(p,q,pen,w):
        v=[p]
        for x,y in VIA.get(s,((),()))[w]:
            I=np.argwhere(ok); v.append(tuple(I[np.hypot((I[:,1]+.5)*g-x,(I[:,0]+.5)*g-y).argmin()]))
        v.append(q); o=[]
        for a_,b_ in zip(v,v[1:]): o+=path(a_,b_,pen)[1 if o else 0:]
        return o
    one=np.ones(X.shape); go=via(A,B,one,0)
    # way back: to port of the way in, about sep metres off where there is room
    sep=max(300,2.2*gm); L=LineString(go); D=np.full(X.shape,9e9); side=np.zeros(X.shape)
    for (x1,y1),(x2,y2) in zip(go,go[1:]):
        dx,dy=x2-x1,y2-y1; t=np.clip(((X-x1)*dx+(Y-y1)*dy)/(dx*dx+dy*dy),0,1); e=np.hypot(X-x1-t*dx,Y-y1-t*dy)*u; k=e<D; D[k]=e[k]; side[k]=np.sign(dx*(Y-y1)-dy*(X-x1))[k]
    pen=np.where(D<sep,1+4*(1-D/sep),1.)*np.where((side>0)&(D<4*sep),1.8,1.)      # y south: positive cross = starboard
    if s in ONE_CHANNEL: pen=one
    h1=math.degrees(math.atan2(A[0]-B[0],A[1]-B[1]))
    fit=~(np.abs((lane-h1+180)%360-180)>85)
    def near(P,free):
        cand=np.argwhere(ok&fit&(D>=.7*sep)&(D<6*sep)&(side<0))
        if not len(cand): return P
        q=np.hypot(*((cand-np.array(P)).T))*gm+np.where(np.isnan(lane[cand[:,0],cand[:,1]])&inl.any(),free,0); m=q.argmin()
        return tuple(cand[m]) if q[m]<8*sep else P
    z=near(A,2*sep); B2=near(B,2*sep) if kind=='x' else B
    back=via(B2,z,pen,1)
    if len(go)<2 or len(back)<2: return s,None,'no path'
    dl0=min([dl[int(y/g),int(x/g)] for x,y in go+back])
    def clear(p,q):
        k=int(math.dist(p,q)/g*3)+2; x=np.linspace(p[0],q[0],k); y=np.linspace(p[1],q[1],k); i,j=(y/g).astype(int),(x/g).astype(int)
        return (deep[i,j]&(dl[i,j]>=min(.6*clr,dl0))).all()
    def simp(P):
        Q=np.array(P); o=[0]; i=0
        while i<len(P)-1:
            j=i+1
            for k in range(min(len(P)-1,i+400),i+1,-1):
                d=Q[k]-Q[i]; m=math.hypot(*d); v=Q[i:k+1]-Q[i]
                if m and np.abs(v[:,0]*d[1]-v[:,1]*d[0]).max()/m<=2.5*g and clear(P[i],P[k]): j=k; break
            o.append(j); i=j
        return [P[k] for k in o]
    go,back=simp(go),simp(back); pts=go+(back[1:] if B2==B else back); 
    if math.dist(pts[-1],pts[0])>1e-6: pts.append(pts[0])
    pts=[(round(float(x),1),round(float(y),1)) for x,y in pts]
    LL=LineString(pts); kml=LL.length*u/1000
    # share of the route in a lane against its flow
    con=tot=0
    for p,q in zip(pts,pts[1:]):
        k=max(2,int(math.dist(p,q)/g)); h=math.degrees(math.atan2(q[1]-p[1],q[0]-p[0]))%360
        for t in np.linspace(0,1,k):
            i,j=min(ny-1,int((p[1]+t*(q[1]-p[1]))/g)),min(nx-1,int((p[0]+t*(q[0]-p[0]))/g)); v=lane[i,j]
            if v==v: tot+=1; con+=abs((v-h+180)%360-180)>100
    return s,dict(kind=kind,name=name,u=u,pts=pts,turn=len(go)-1,land_km=round(LL.intersection(land).length*u/1000,3),km=round(kml,1),clr=clr,sea_off=round(da),term_off=round(db),lane=int(tot),against=int(con),draft=12.8,nodepth=round(nodepth,2),W=W,H=H),''
if __name__=='__main__':
    W=named()
    try: O=json.load(open('routes.json'))
    except Exception: O={}
    with Pool(10) as p:
        for s,r,e in p.imap_unordered(solve,W):
            if r is None: print(s,'FAILED',e); O.pop(s,None); continue
            O[s]=r; print(f"{s:18} {r['km']:6} km pts {len(r['pts']):3} clr {r['clr']:3} sea_off {r['sea_off']:5} term_off {r['term_off']:5} land {r['land_km']} lane {r['lane']}/{r['against']} nodepth {r['nodepth']} draft {r['draft']}",flush=True)
    json.dump(O,open('routes.json','w'))
