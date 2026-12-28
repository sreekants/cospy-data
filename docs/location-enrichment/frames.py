# Latitude and longitude frame of every map -> frames.json [south, west, north, east]. frames.py
import sqlite3,glob,json
from common import *
from pyproj import Transformer
F={}
for f in sorted(glob.glob(R+'map/*/*/land.s3db')):
    s='/'.join(f.split('/')[-3:-1])
    c=dict(sqlite3.connect(f'file:{f}?mode=ro',uri=True).execute('select name,value from configs'))
    if 'map.crs' not in c or s in('se/stockholm',): continue
    T=Transformer.from_crs(c['map.crs'],'EPSG:4326',always_xy=True); k=float(c['map.unit.metres.x']); b=[float(v) for v in c['map.bounds'].split(',')]
    e,n=float(c['map.origin.easting']),float(c['map.origin.northing'])
    P=[T.transform(e+x*k,n-y*k) for x in(b[0],b[2]) for y in(b[1],b[3])]
    F[s]=[min(p[1] for p in P),min(p[0] for p in P),max(p[1] for p in P),max(p[0] for p in P)]
json.dump(F,open('frames.json','w'),indent=0); print(len(F))
