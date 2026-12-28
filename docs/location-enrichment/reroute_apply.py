# Writes the trips of reroute.json and each ship's start, loop and draught. reroute_apply.py <cc/loc> ...
import json,sqlite3,re,csv,collections
from common import *
N=named(); R+='simulation/'; F=[q for q in json.load(open('reroute.json')) if q['site'] in N]
def put(path,rows):
    crlf=b'\r\n' in open(path,'rb').read(); e='\r\n' if crlf else '\n'
    with open(path,'w',newline='') as f:
        w=csv.writer(f,lineterminator=e); w.writerow('id,t,x,y,z,sog,cog,action,comment'.split(','))
        for i,(x,y,s,a,c) in enumerate(rows,1): w.writerow([i,0,f'{float(x):g}',f'{float(y):g}',0,s,0,a,c])
files=collections.Counter(q['file'] for q in F); assert max(files.values())==1
for q in F:
    n=len(q['pts']); k=q['turn']
    rows=[[x,y,f'{s:.6g}','','Turning point' if i==k else 'Start' if i==0 else 'Back at the start' if i==n-1 else ''] for i,((x,y),s) in enumerate(zip(q['pts'],q['sog']))]
    put(R+q['site']+'/trip/'+os.path.basename(q['file']),rows); c=sqlite3.connect(R+q['site']+'/vessel.s3db'); st=c.execute('select settings from vessels where id=?',(q['vid'],)).fetchone()[0]; st=re.sub(r' ?draft=\S+','',st)
    if 'loop=true' not in st: st+=' loop=true'
    if q['draft']<q['mdraft']: st+=f" draft={q['draft']:g}"
    c.execute('update vessels set position=?,settings=? where id=?',(f"{q['pts'][0][0]:g},{q['pts'][0][1]:g},0",st,q['vid'])); c.commit(); c.close()
print(len(F),'merchant ships')
