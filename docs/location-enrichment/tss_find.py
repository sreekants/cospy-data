# Charted routeing measures (OpenStreetMap seamarks) inside each site's frame, beside what the map already has. tss_find.py <cc/loc> ...
# Needs frames.json (frames.py). Keeps the answer in tss.<cc>_<loc>.json; delete it to ask again. Changes no map.
import json,math,time,sqlite3,collections,urllib.parse,urllib.request
from common import *
F=json.load(open('frames.json')); KIND={303000:'lane',304000:'two-way lane',305000:'separation zone',302000:'fairway',310000:'precautionary area'}
SERVERS=('https://overpass-api.de/api/interpreter','https://overpass.private.coffee/api/interpreter')
for s in named():
    a,b,c,d=F[s]; f=f"tss.{s.replace('/','_')}.json"; bb=f'({a:.4f},{b:.4f},{c:.4f},{d:.4f})'
    if not os.path.exists(f):
        q=f'[out:json][timeout:90];(way["seamark:type"~"^(separation_|two-way_route|recommended_t|precautionary_area|inshore_traffic_zone|traffic_separation)"]{bb};relation["seamark:type"~"^(separation_|precautionary_area|inshore_traffic_zone)"]{bb};);out geom;'
        for u in SERVERS:
            try: r=urllib.request.urlopen(urllib.request.Request(u,urllib.parse.urlencode({'data':q}).encode(),UA),timeout=120).read(); json.loads(r); open(f,'wb').write(r); break
            except Exception as e: print(s,u.split('/')[2],e)
        else: continue
        time.sleep(2)
    m=sqlite3.connect(f'file:{R}map/{s}/sea.s3db?mode=ro',uri=True); k=collections.Counter(KIND[t] for t, in m.execute('select type from isohypses') if t in KIND)
    print('==',s,[round(x,3) for x in F[s]],'| in the map:',dict(k) or 'nothing')
    for e in json.load(open(f))['elements']:
        p=[(x['lat'],x['lon']) for x in e.get('geometry',[]) if x]
        if len(p)<2: print('  ',e['type'],e['id'],e['tags'].get('seamark:type'),'(relation: look at its members)'); continue
        w=math.cos(math.radians(a)); L=sum(math.hypot(p[i+1][0]-p[i][0],(p[i+1][1]-p[i][1])*w) for i in range(len(p)-1))*111.2; br=(math.degrees(math.atan2((p[-1][1]-p[0][1])*w,p[-1][0]-p[0][0]))+360)%360
        print('  ',e['type'],e['id'],e['tags']['seamark:type'],f'{len(p)} points {L:.1f} km bearing {br:.0f}',{x:y for x,y in e['tags'].items() if x!='seamark:type'})
