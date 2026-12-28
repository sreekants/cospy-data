# Draws each site to $ENRICH_WORK/plot.<cc>_<loc>.png: land, depth, lanes (arrow = flow), zones, all trips, and the own ship in red. plot.py <cc/loc> ...
# A route planned by route.py but not yet written is drawn dashed. Read-only.
import json,math,csv
from common import *
from route import load
import matplotlib; matplotlib.use('Agg'); import matplotlib.pyplot as plt
from matplotlib.path import Path as MPath
from matplotlib.patches import PathPatch
from shapely.geometry.polygon import orient
P=json.load(open('routes.json')) if os.path.exists('routes.json') else {}
def fill(ax,g,**k):
    for q in getattr(g,'geoms',[g]):
        if q.geom_type!='Polygon' or q.is_empty: continue
        rings=[orient(q).exterior,*orient(q).interiors]          # holes run the other way round, so water inside land stays open
        ax.add_patch(PathPatch(MPath.make_compound_path(*[MPath(list(r.coords),closed=True) for r in rings]),**k))
for s in named():
    cfg,land,sea,lanes=load(s); W,H=[float(v) for v in cfg['map.bounds'].split(',')][2:]; fig,ax=plt.subplots(figsize=(12,12*H/W+.5)); ax.set_facecolor('#eef5fb')
    for n,t,p,d,st in sorted((q for q in sea if q[1]<200000),key=lambda q:q[3]): fill(ax,p,color=plt.cm.Blues(min(.75,.08+d/40)),lw=0)
    for n,t,p,d,st in sea:
        if t in(305000,310000,311000,312000,314000,315000): fill(ax,p,color={305000:'purple',312000:'green'}.get(t,'orange'),alpha=.25,lw=0)
        if t==303000:
            fill(ax,p,color='gold',alpha=.4,lw=0)
            if n in lanes and not p.is_empty: c=p.representative_point(); h=math.radians(lanes[n]); ax.annotate('',(c.x+W*.04*math.cos(h),c.y+W*.04*math.sin(h)),(c.x,c.y),arrowprops=dict(arrowstyle='->',color='k'))
    fill(ax,land,color='#c9bfa8',lw=0); D=f'{R}simulation/{s}/trip/'
    for f in sorted(os.listdir(D)):
        q=[(float(r['x']),float(r['y'])) for r in csv.DictReader(open(D+f)) if r.get('x')]; own=f=='container.csv'
        ax.plot(*zip(*q),'r-' if own else '-',lw=1.8 if own else .8,zorder=5 if own else 4)
    if s in P: ax.plot(*zip(*P[s]['pts']),'k--',lw=1,zorder=6)
    ax.set(xlim=(0,W),ylim=(H,0),aspect='equal',title=s); fig.savefig(f"plot.{s.replace('/','_')}.png",dpi=80,bbox_inches='tight'); plt.close(fig); print(f"{WORK}/plot.{s.replace('/','_')}.png")
