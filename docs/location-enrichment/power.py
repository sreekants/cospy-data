# Daily weather 2015-2024 at each site from NASA POWER -> pw/. Skips what is there. power.py <cc/loc> ...
import json,urllib.request,time
from common import *
from concurrent.futures import ThreadPoolExecutor
F=json.load(open('frames.json')); S=named(); os.makedirs('pw',exist_ok=True)
def g(s):
    f='pw/'+s.replace('/','_')+'.json'
    if os.path.exists(f): return
    a,b,c,d=F[s]; u=f'https://power.larc.nasa.gov/api/temporal/daily/point?parameters=T2M_MAX,T2M_MIN,PRECTOTCORR,WS10M_MAX,WD10M,RH2M&community=RE&latitude={(a+c)/2:.3f}&longitude={(b+d)/2:.3f}&start=20150101&end=20241231&format=JSON'
    for k in range(3):
        try:
            r=urllib.request.urlopen(urllib.request.Request(u,headers=UA),timeout=90).read(); json.loads(r); open(f,'wb').write(r); return
        except Exception as e: m=str(e); time.sleep(5*(k+1))
    print(s,m)
with ThreadPoolExecutor(3) as p: list(p.map(g,S))
print(len(S),'sites asked,',len(os.listdir('pw')),'files')
