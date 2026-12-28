# Searches spacing and headstart of the HD route records so that no two ships start close together (goal 350 m, 180 m at the least).
# hdta_space.py <cc/loc> ...
import sqlite3,re,csv,math
from common import *
import numpy as np
from multiprocessing import Pool
M=R+'map/'; R+='simulation/'; GOAL=350.
def do(s):
    c=sqlite3.connect(R+s+'/vessel.s3db'); u=float(dict(sqlite3.connect(f'{M}{s}/land.s3db').execute('select name,value from configs'))['map.unit.metres.x']); fixed=[]; recs=[]
    for i,nm,st,p in c.execute("select id,name,settings,position from vessels where enabled=1").fetchall():
        t=re.search(r'scenario=(\S+)',st or ''); m=re.search(r'/trip/(\S+)',st or '')
        if t and 'hdta' not in t[1].split(','): continue
        if not m: 
            continue
        P=[(float(r['x']),float(r['y']),float(r.get('sog') or 0)) for r in csv.DictReader(open(f'{R}{s}/trip/{m[1]}')) if r.get('x')]
        if any(q[2]<=0 for q in P[:-1]): fixed.append([[P[0][0]*u,P[0][1]*u]]); continue
        L=np.array([math.dist(p[:2],q[:2])/p[2] for p,q in zip(P,P[1:])]); cum=np.concatenate([[0],L.cumsum()]); XY=np.array([p[:2] for p in P])*u
        f=lambda T,cum=cum,XY=XY:np.stack([np.interp(np.mod(T,cum[-1]),cum,XY[:,0]),np.interp(np.mod(T,cum[-1]),cum,XY[:,1])],1)
        a=lambda k,d:float((re.search(k+r'=([\d.]+)',st) or [0,d])[1]); n=int(a('count',1))
        if nm.startswith('HD '): recs.append([i,nm,st,n,cum[-1],f])
        else: fixed.append(f(a('headstart',0)+np.arange(n)*a('spacing',120)))
    if not recs: return s,None,0,0
    fx=np.concatenate(fixed) if fixed else np.zeros((0,2)); rnd=np.random.default_rng(1)
    def cost(A,B,self=False):
        if len(A)==0 or len(B)==0: return 0.
        d=np.hypot(A[:,None,0]-B[None,:,0],A[:,None,1]-B[None,:,1]); 
        if self: d=d+np.eye(len(A))*1e9
        v=np.clip(GOAL-d,0,None)/GOAL; return float((v**2+20*(d<180)*(1+v)).sum())/(2 if self else 1)
    T=lambda r,h,sp:r[5](h+np.arange(r[3])*sp)
    best=None
    for start in range(4):
        cur=[]
        for r in recs: sp=r[4]/r[3]; h=rnd.uniform(0,sp); cur.append([h,sp,T(r,h,sp)])
        tot=1e9
        for it in range(6):
            for k,r in enumerate(recs):
                oth=np.concatenate([fx]+[x[2] for j,x in enumerate(cur) if j!=k]); b=(cost(cur[k][2],oth)+cost(cur[k][2],cur[k][2],True),cur[k])
                for fr in (1,.97,.94,.9,.86,.8):
                    sp=r[4]/r[3]*fr
                    for h in np.linspace(1,r[4]-1,160):
                        P=T(r,h,sp); v=cost(P,oth)
                        if v<b[0]: v+=cost(P,P,True)
                        if v<b[0]: b=(v,[h,sp,P])
                cur[k]=b[1]
            al=np.concatenate([fx]+[x[2] for x in cur]); new=cost(al,al,True)
            if new>=tot-1e-6: break
            tot=new
        if best is None or tot<best[0]: best=(tot,cur)
        if best[0]==0: break
    al=np.concatenate([fx]+[x[2] for x in best[1]]); d=np.hypot(al[:,None,0]-al[None,:,0],al[:,None,1]-al[None,:,1])+np.eye(len(al))*1e9; d[:len(fx),:len(fx)]=1e9
    for r,(h,sp,_) in zip(recs,best[1]):
        st=re.sub(r'headstart=\S+',f'headstart={h:.0f}',re.sub(r'spacing=\S+',f'spacing={sp:.0f}',r[2])); c.execute('update vessels set settings=? where id=?',(st,r[0]))
    c.commit(); return s,len(al),round(d.min()),int((d<180).sum()/2)
if __name__=='__main__':
    with Pool(8) as p:
        for s,n,m,k in p.imap_unordered(do,named(),chunksize=1):
            if n: print(f'{s:18} ships on trips {n:3} closest start {m:4} m, pairs under 180 m {k}',flush=True)
