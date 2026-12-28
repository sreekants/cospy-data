# Writes the own ship (True North, imo 2389929) and trip/container.csv from routes.json. own_write.py <cc/loc> ...
# Identity comes from sg/singapore; speed 10.8 m/s, divided by the map scale.
import json,sqlite3,re,math
from common import *
N=named(); A=json.load(open('routes.json')); O={s:A[s] for s in N}; R+='simulation/'
ref=sqlite3.connect(f'file:{R}sg/singapore/vessel.s3db?mode=ro',uri=True).execute("select name,guid,type,imo,mmsi,dimension,X,R,weight,behavior,sprite from vessels where id=101").fetchone(); assert ref[0]=='True North'
new=upd=0
for s,r in O.items():
    d=R+s; t=d+'/trip/container.csv'; os.makedirs(d+'/trip',exist_ok=True); sog=float(f"{10.8/r['u']:.6g}"); P=r['pts']; n=len(P); k=r['turn']
    lab={0:'Sea end, start' if r['kind']=='t' else 'Entry',k:(r['name'] if r['kind']=='t' else 'Far end, turns back'),n-1:'Back at the start'}
    crlf=os.path.exists(t) and b'\r\n' in open(t,'rb').read()
    out=['id,t,x,y,z,sog,cog,action,comment']+[f"{i+1},0,{x:g},{y:g},0,{sog:g},0,,"+(f'"{lab[i]}"' if ',' in lab.get(i,'') else lab.get(i,'')) for i,(x,y) in enumerate(P)]
    open(t,'w',newline='').write(('\r\n' if crlf else '\n').join(out)+('\r\n' if crlf else '\n'))
    c=sqlite3.connect(d+'/vessel.s3db'); pos=f"{P[0][0]:g},{P[0][1]:g},0"; path=f'pathfile=$(DB)/simulation/{s}/trip/container.csv'; dr=f" draft={r['draft']:g}" if r['draft']!=12.8 else ''
    row=c.execute("select id,settings from vessels where imo='2389929'").fetchall(); assert len(row)<2
    if row:
        st=re.sub(r' ?draft=\S+','',row[0][1]); st=re.sub(r'pathfile=\S+',lambda m:path,st)+dr
        c.execute('update vessels set position=?,settings=? where id=?',(pos,st,row[0][0])); upd+=1
    else:
        assert not c.execute('select 1 from vessels where id=101 or guid=?',(ref[1],)).fetchone(),s
        c.execute('insert into vessels(id,name,guid,type,imo,mmsi,dimension,position,X,R,weight,behavior,sprite,settings,enabled) values(101,?,?,?,?,?,?,?,?,?,?,?,?,?,1)',(*ref[:6],pos,*ref[6:],f'ship.model=$(CONFIG)/vehicle/ship/container.yaml {path} loop=true color=#8B4500{dr}')); new+=1
    c.commit(); c.close()
print('updated',upd,'added',new)
