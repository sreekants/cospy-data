# Reviews every ship with a trip: land, depth against draught, lane direction, separation zones, gap at the loop, shared starts,
# and a sea end far from the own ship's (upriver or inside a bay instead of the open sea?).
# Read-only. check.py <cc/loc> ...
import sys,os,re,csv,json,math,sqlite3,yaml,collections
from common import *
from route import load
import numpy as np
from shapely.geometry import LineString,Point
from shapely import STRtree
from multiprocessing import Pool
SITES=json.load(open(HERE+'/sites.json')); REV={'Ferry','FishingVessel','Motorboat','SailingVessel','RestrictedAbilityManeuver'}
MOD={}
def model(m):
    if m not in MOD:
        y=yaml.safe_load(open(f'{R}vehicle/ship/{m}.yaml')); MOD[m]=(float((y.get('physics') or {}).get('draft') or 0),float((y.get('maneuverability') or {}).get('service_speed') or 0))
    return MOD[m]
def one(s):
    cfg,land,sea,lanes=load(s); u=float(cfg['map.unit.metres.x']); B=[float(v) for v in cfg['map.bounds'].split(',')]
    dep=[(p,(float(q[1]) if (q:=re.search(r'depth_max=([\d.]+)',st)) else 1e4 if d>=20 else d)) for n,t,p,d,st in sea if t<200000]; T=STRtree([p for p,_ in dep])
    LN=[(p,lanes[n]) for n,t,p,d,st in sea if t==303000 and n in lanes]; SZ=[p for n,t,p,d,st in sea if t==305000]
    out=[]; edge=lambda p:min(p[0]-B[0],p[1]-B[1],B[2]-p[0],B[3]-p[1]); OF=f'{R}simulation/{s}/trip/container.csv'; O=[(float(r['x']),float(r['y'])) for r in csv.DictReader(open(OF)) if r.get('x')] if SITES.get(s,'x')[0]=='t' and os.path.isfile(OF) else []; starts=collections.defaultdict(list)
    c=sqlite3.connect(f'file:{R}simulation/{s}/vessel.s3db?mode=ro',uri=True)
    for vid,n,b,st,pos,X in c.execute('select id,name,behavior,settings,position,X from vessels where enabled=1'):
        st=st or ''; b=(b or '').split('.')[-1]; pf=re.search(r'pathfile=(\S+)',st); m=(re.search(r'vehicle/ship/(\w+)',st) or [0,None])[1]
        if not pf: continue
        f=pf[1].replace('$(DB)',R.rstrip('/')); 
        if not os.path.isfile(f): out.append((vid,n,b,m,'MISSING FILE')); continue
        rows=[r for r in csv.DictReader(open(f)) if r.get('x')]; P=[(float(r['x']),float(r['y'])) for r in rows]; sp=[float(r['sog'])*u for r in rows]
        dr,sv=model(m) if m else (0,0); q=re.search(r'draft=([\d.]+)',st); dr=float(q[1]) if q else dr
        L=LineString(P); km=L.length*u/1000; W=[]
        x=L.intersection(land).length*u
        if x>60: W.append(f'land {x/1000:.2f}km')
        N=max(20,min(600,int(L.length*u/60))); sh=ag=ln=sz=fl=0
        for i in range(N):
            a=L.interpolate(i/N,normalized=True); e=L.interpolate(min(1,(i+.3)/N),normalized=True); h=math.degrees(math.atan2(e.y-a.y,e.x-a.x))%360
            dm=[dep[k][1] for k in T.query(a,predicate='intersects')]
            if dm and max(dm)<dr: sh+=1
            hs=[v for p,v in LN if p.intersects(a)]
            if hs: ln+=1; ag+=min(abs((v-h+180)%360-180) for v in hs)>100
            sz+=any(p.intersects(a) for p in SZ)
        fl=sum('fishing' in (r.get('action') or '') and any(p.intersects(Point(q)) for p,_ in LN) for r,q in zip(rows,P))
        if sh/N>.05: W.append(f'shallow {sh/N:.0%}')
        if b=='ContainerShip' and ag/N>.05: W.append(f'against lane {ag/N:.0%}')
        if sz/N>.1: W.append(f'sepzone {sz/N:.0%}')
        if fl: W.append(f'fishing in lane {fl}')
        g=math.dist(P[0],P[-1])*u
        if 'loop=true' in st and b not in REV and g>max(sp)*30+50: W.append(f'gap {g/1000:.1f}km')
        if km<1.5: W.append(f'short {km:.1f}km')
        if O and b=='ContainerShip' and (z:=math.dist(min(O,key=edge),min(P,key=edge))*u/1000)>max(8,.4*max(B[2]-B[0],B[3]-B[1])*u/1000): W.append(f'other sea end {z:.0f}km from the own ship')
        if any(not(B[0]<=x_<=B[2] and B[1]<=y_<=B[3]) for x_,y_ in P): W.append('outside')
        if len(P)<4 and b=='ContainerShip': W.append(f'{len(P)} points')
        if len(set(P))<2: W.append('no move')
        hd='headstart' in st or 'delay' in st
        starts[P[0] if not hd else (vid,)].append(n)
        out.append((vid,n,b,m,f'{km:.0f}km {min(sp):.1f}-{max(sp):.1f}m/s d{dr:g}',W,os.path.basename(f)))
    du=[v for v in starts.values() if len(v)>1]
    return s,out,du
if __name__=='__main__':
    L=named(); tot=collections.Counter(); bad=collections.Counter()
    with Pool(8) as p:
        for s,o,du in p.imap(one,L):
            w=[x for x in o if len(x)<6 or x[5]]; tot['ships']+=len(o); tot['bad']+=len(w)
            for x in o:
                key=x[1] if s.split('/')[0] in('no','tk','de','be','nl','dk','es','fi','om','po') else ' '.join(x[1].split()[1:]) or x[1]
                bad[(key,bool(len(x)<6 or x[5]))]+=1
            print(f'== {s} {len(o)} ships',('SAME START '+str(du)) if du else '')
            for x in w: print('    ',x[0],x[1],x[2],x[3],*x[4:])
    print(tot); print(sorted(bad.items()))
