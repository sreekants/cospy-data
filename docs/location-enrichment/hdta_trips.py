# Gives every HD route record its own copy of the trip file (the validator refuses a shared one) and lists starts closer than 250 m.
# hdta_trips.py <cc/loc> ...
import sqlite3,re,shutil,csv,math,itertools
from common import *
M=R+'map/'; R+='simulation/'; n=0; close=[]
for s in named():
    c=sqlite3.connect(R+s+'/vessel.s3db')
    for i,nm,st in c.execute("select id,name,settings from vessels where name like 'HD %' and settings like '%pathfile=%'").fetchall():
        f=re.search(r'/trip/(\S+)',st)[1]; g=f"hdta.{nm[3:].lower()}.csv"
        if f!=g: shutil.copyfile(f'{R}{s}/trip/{f}',f'{R}{s}/trip/{g}'); c.execute('update vessels set settings=? where id=?',(st.replace('/trip/'+f,'/trip/'+g),i)); n+=1
    c.commit(); u=float(dict(sqlite3.connect(f'{M}{s}/land.s3db').execute('select name,value from configs'))['map.unit.metres.x']); pos=[]
    for nm,st,p,b in c.execute("select name,settings,position,behavior from vessels where enabled=1"):
        t=re.search(r'scenario=(\S+)',st or ''); m=re.search(r'/trip/(\S+)',st or '')
        if (t and 'hdta' not in t[1].split(',')) or not m: continue
        P=[(float(r['x']),float(r['y']),float(r.get('sog') or 0)) for r in csv.DictReader(open(f'{R}{s}/trip/{m[1]}')) if r.get('x')]
        if any(q[2]<=0 for q in P[:-1]): continue
        a=lambda k,d:float((re.search(k+r'=([\d.]+)',st) or [0,d])[1])
        for k in range(int(a('count',1))):
            T=a('headstart',0)+k*a('spacing',120)
            L=[math.dist(p[:2],q[:2])/p[2] for p,q in zip(P,P[1:])]; T%=sum(L) or 1
            for d,p,q in zip(L,P,P[1:]):
                if T<=d and d>0: pos.append((nm,p[0]+(q[0]-p[0])*T/d,p[1]+(q[1]-p[1])*T/d)); break
                T-=d
    for x,y in itertools.combinations(pos,2):
        d=math.dist(x[1:],y[1:])*u
        if d<250 and ('HD' in x[0] or 'HD' in y[0]): close.append((s,x[0],y[0],round(d)))
    c.close()
print('trip files given',n,'| starts closer than 250 m:',len(close)); print(*close[:60],sep='\n')
