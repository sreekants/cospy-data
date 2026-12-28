# Writes the rows of hdta.json, all named "HD ...". Replaces the site's earlier HD rows, so it can be repeated. hdta_apply.py <cc/loc> ...
import math,json,sqlite3,re,uuid,random,csv
from common import *
N=named(); R+='simulation/'; A=[r for r in json.load(open('hdta.json')) if r[0] in N]; tot=0
for s,p0,tg,rows,new,note in A:
    c=sqlite3.connect(R+s+'/vessel.s3db'); c.execute("delete from vessels where name like 'HD %'"); rnd=random.Random(f'hdta-{s}'); imos={r[0] for r in c.execute('select imo from vessels')}; mm={str(r[0]).split()[0] for r in c.execute('select mmsi from vessels') if r[0]}
    for f,q in new.items():
        with open(R+s+'/trip/'+f,'w',newline='') as h:
            w=csv.writer(h,lineterminator='\n'); w.writerow('id,t,x,y,z,sog,cog,action,comment'.split(',')); n=len(q['pts'])
            for i,(x,y) in enumerate(q['pts']): w.writerow([i+1,0,f'{x:g}',f'{y:g}',0,f"{q['v']:.6g}",0,'','Start' if i==0 else 'Turning point' if i==q['turn'] else 'Back at the start' if i==n-1 else ''])
    for name,b,pos,st in rows:
        def rz(m):
            x,y,w,h=[float(v) for v in m[1].split(',')]; X0,Y0=math.ceil(x),math.ceil(y); return f'zone={X0},{Y0},{math.floor(x+w)-X0},{math.floor(y+h)-Y0}'
        st=re.sub(r'zone=(\S+)',rz,st)
        while True:
            six=f'9{rnd.randrange(10**4,10**5)}'; imo=six+str(sum(int(d)*w for d,w in zip(six,range(7,1,-1)))%10)
            if imo not in imos: imos.add(imo); break
        while True:
            m=str(rnd.randrange(2*10**8,77*10**7))
            if m not in mm: mm.add(m); break
        X='0.05,0.05' if 'Brownian' in b else '0,0'
        if 'Brownian' in b:
            u=float(dict(sqlite3.connect(f"file:{R}../map/{s}/land.s3db?mode=ro",uri=True).execute('select name,value from configs'))['map.unit.metres.x']); X=f'{1.5/u:.4g},{1.5/u:.4g}'
        c.execute('insert into vessels(name,guid,type,imo,mmsi,dimension,position,X,R,weight,behavior,sprite,settings,enabled) values(?,?,?,?,?,?,?,?,?,?,?,?,?,1)',(name,str(uuid.UUID(int=rnd.getrandbits(128),version=4)),100000,imo,m,'10,3,-1',f'{pos[0]:g},{pos[1]:g},0',X+',0,0,0,0,0,0,0,0,0,0','0,0,0,0,0,0,0,0,0,0,0,0',None,b,'img/vessel.png',st)); tot+=1
    c.commit(); c.close()
print('rows added',tot)
