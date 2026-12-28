# Runs one prepared case in this process and records how far every vessel moves -> <case>/moves.json.
# PYTHONPATH=<cospy>/src moves.py <case folder of run/make_runs.sh> <cc/loc>. Ports follow the case number, so cases can run side by side.
import os,sys,time,math,json,re
case,site=sys.argv[1:3]; K=int(re.search(r'case(\d+)$',case)[1]); C=os.environ.get('COS_DATA') or os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)),'..','..')); os.environ['COS_ROOT']=C; os.environ['COS_CONFIG']=case; os.environ['SDL_VIDEODRIVER']='dummy'
os.chdir(case); import sqlite3
from shapely.geometry import Polygon,Point
from shapely.ops import unary_union
from shapely.prepared import prep
from cos.core.simulation.Simulation import Simulation
c=sqlite3.connect(f'file:{C}/config/map/{site}/land.s3db?mode=ro',uri=True); cfg=dict(c.execute('select name,value from configs')); u=float(cfg['map.unit.metres.x']); W,H=[float(v)*u for v in cfg['map.bounds'].split(',')][2:]
L=prep(unary_union([Polygon([tuple(float(v)*u for v in q) for q in re.findall(r'(-?[\d.]+)\s*,\s*(-?[\d.]+)',p)]).buffer(0) for p,t in c.execute('select path,type from isohypses') if t in(100000,200000,300000,400000)]).buffer(-15))
sim=Simulation.instance(); sim.start({'image':None,'port':7000+2*K,'bridge_port':9700+K}); T={}; n=0
t0=time.time()
while sim.runner.runnable() and time.time()-t0<100:
    for v in sim.objects.get_all('/World/Vehicle/Vessel'):
        q=v.actor.rect; q=getattr(q,'position',q) if not hasattr(q,'center') else (q.center() if callable(q.center) else q.center); r=[float(a) for a in list(q)[:2]]; T.setdefault((v.config['name'],str(v.config.get('guid') if hasattr(v.config,'get') else id(v)),type(v.actor).__name__+'|'+str(v.config['behavior'] if 'behavior' in v.config else '')),[]).append(r)
    n+=1; time.sleep(.25)
try: sim.stop()
except Exception as e: print('stop',e)
o=[]
for k,P in T.items():
    d=sum(math.dist(a,b) for a,b in zip(P,P[1:])); land=sum(L.contains(Point(p)) for p in P)/len(P); out=sum(not(-50<=p[0]<=W+50 and -50<=p[1]<=H+50) for p in P)/len(P); o.append((k[0],k[2],round(d,1),round(land,2),round(out,2),[round(P[0][0]/u,1),round(P[0][1]/u,1)]))
json.dump(dict(site=site,n=n,ships=o),open(case+'/moves.json','w')); os._exit(0)
