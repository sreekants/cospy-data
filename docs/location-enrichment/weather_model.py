# Weather model of each named site from stats.json -> config/weather/sites.yaml; sites not named keep their entry. weather_model.py <cc/loc> ...
# zone() maps a country to a climate name and OPEN lists the Norwegian coasts with hurricane-force winter storms: extend both for a new region.
import json,math,numpy as np,yaml
from common import *
import stats
from multiprocessing import Pool
ST=json.load(open('stats.json')); ns=vars(stats)
from shapely.geometry import box
NAMES=['N','NNE','NE','ENE','E','ESE','SE','SSE','S','SSW','SW','WSW','W','WNW','NW','NNW']
P0=yaml.safe_load(open(R+'weather/profiles.yaml'))['profiles']
STN=json.load(open(HERE+'/stations.json'))      # daily strongest wind at a station, where the 50 km data cell hides the coastal gales
OPEN={'no/alesund','no/bergen','no/sture'}
NA={'ca/montreal':'st-lawrence','ca/vancouver':'pacific-northwest','us/seattle':'pacific-northwest','us/oakland':'california','us/losangeles':'california','us/longbeach':'california','mx/lazarocardenas':'mexican-pacific','mx/manzanillo':'mexican-pacific','mx/veracruz':'gulf-of-mexico','us/houston':'gulf-of-mexico','us/newyork':'us-east-coast','us/virginia':'us-east-coast','us/charleston':'us-southeast','us/savannah':'us-southeast','us/jacksonville':'us-southeast','pa/balboa':'tropical','pa/colon':'tropical','do/caucedo':'caribbean','jm/kingston':'caribbean','pr/sanjuan':'caribbean'}
def zone(s):
    c=s.split('/')[0]
    if s in NA: return NA[s]
    return {'ae':'gulf','om':'gulf','pk':'arabian-sea','in':'arabian-sea','bd':'bay-of-bengal','lk':'tropical','id':'tropical','my':'tropical','ph':'tropical','th':'tropical','vn':'tropical','hk':'south-china','tw':'south-china','jp':'japan','kr':'korea','no':'nordic','fi':'nordic','dk':'nordic','po':'nordic','tk':'straits','es':'mediterranean','be':'northsea','nl':'northsea','de':'northsea'}.get(c) or ('south-china' if s in('cn/guangzhou','cn/shenzhen','cn/xiamen') else 'east-china')
def do(s):
    o=ST[s]; D=json.load(open('pw/'+s.replace('/','_')+'.json'))['properties']['parameter']; A={k:np.array(list(v.values())) for k,v in D.items()}; ok=np.all([v>-900 for v in A.values()],0); A={k:v[ok] for k,v in A.items()}
    W,R,tm,tn,RH=A['WS10M_MAX'],A['PRECTOTCORR'],(A['T2M_MAX']+A['T2M_MIN'])/2,A['T2M_MIN'],A['RH2M']; yr=len(W)/365.25
    cell=box(o['lon']-.3125,o['lat']-.25,o['lon']+.3125,o['lat']+.25); lf=sum(ns['G'][k].buffer(0).intersection(cell).area for k in ns['T'].query(cell))/cell.area
    W=W*(1+(np.clip(1.8-.055*W,.95,1.5)-1)*min(1,lf))             # over-water wind where the cell is land (SPM R_L)
    if s in STN: W=np.interp(W.argsort().argsort()/(len(W)-1)*100,range(101),STN[s]['daily_max_quantiles_ms'])      # same days, wind of the measuring station
    P=ns['sea_pts'](s); fa=np.array([[ns['fetch'](p,i*22.5) for i in range(16)] for p in P]) if P else np.full((1,16),3.)
    cs=[(d,math.cos(math.radians(22.5*d))) for d in(-2,-1,0,1,2)]; eff=np.array([[sum(min(r[(i+d)%16],300)*c for d,c in cs)/sum(c for _,c in cs) for i in range(16)] for r in fa]); fe=np.maximum(np.median(eff,0),2.)
    hs=lambda u,i:min(.0016*u*math.sqrt(fe[i]*1000/9.81),.0246*u*u,14.0)
    q=lambda v,p:float(np.percentile(v,p)); sec=lambda m:np.bincount(np.round(A['WD10M'][m]/22.5).astype(int)%16,minlength=16)
    out={}
    def put(n,lo,hi,m,temp,**k):
        i=k.pop('sector',None); i=int(sec(m).argmax()) if i is None else i
        hi=max(hi,lo+.5); h=(hs(lo,i),hs(hi,i)); a=max(.05,round(h[0],2)); out[n]=dict(wind=[round(lo,1),round(hi,1)],waves=[a,max(a+.05,round(h[1],2))],wind_from=NAMES[i],temperature=[round(temp[0]),max(round(temp[0])+1,round(temp[1]))],**k)
    no=lambda n,r:out.__setitem__(n,dict(viable=False,reason=r))
    allm=W>0; dry=R<.1; out['clearsky']=dict(temperature=[round(q(tm[dry],2)),round(q(tm[dry],98))])
    put('cloudy',q(W,10),q(W,75),allm,(q(tm,2),q(tm,98)))
    hum=(RH>=q(RH,90))&(W<=q(W,40)); put('foggy',max(.5,q(W[hum],5)),min(5,q(W[hum],75)),hum,(q(tm[hum],5),q(tm[hum],95)))
    lr=(R>=1)&(R<10); put('lightrain',q(W[lr],10),q(W[lr],85),lr,(q(tm[lr],5),q(tm[lr],95)))
    hr=R>=q(R,99); put('heavyrain',q(W[hr],25),q(W[hr],95),hr,(q(tm[hr],5),q(tm[hr],95)),precipitation=[7.6,round(min(100,max(12,R.max()/6)),1)])
    sn=(tn<=1)&(tm<=3)&(R>=.5); n=sn.sum()/yr
    if n>=.5: put('snow',q(W[sn],10),q(W[sn],95),sn,(q(tn[sn],10),1),precipitation=[.5,round(min(5,max(1.5,q(R[sn],99)/8)),1)])
    else: no('snow',f"too warm: {'no day' if not sn.any() else f'{sn.sum()} days'} cold enough for snow in 2015-2024, coldest {tn.min():.0f} C")
    st=W>=q(W,98); c=sec(st); top=float(W.max())
    if top>=13.9: put('wind',max(q(W,99),min(10.8,top*.75)),top,st,(q(tm[st],5),q(tm[st],95)))
    else: no('wind',f'no near gale (Beaufort 7, 13.9 m/s): strongest hourly wind in 2015-2024 {top:.0f} m/s')
    cand=[i for i in range(16) if c[i]>=.05*c.sum()]; b=max(cand,key=lambda i:fe[i]); u=top*1.1
    if top<13.9: no('highsea',f'no near gale to raise a sea: strongest hourly wind in 2015-2024 {top:.0f} m/s')
    elif hs(u,b)>=2.5:
        lo=max(q(W,99.5),next(v for v in np.arange(3,80,.1) if hs(v,b)>=2.5)); put('highsea',float(lo),max(u,lo*1.1),st,(q(tm[st],5),q(tm[st],95)),sector=b)
    else: no('highsea',f'sheltered: the strongest winds raise {hs(u,b):.1f} m waves here, a rough sea starts at 2.5 m')
    N=len(o['storms']); w=max(range(16),key=lambda i:fe[i])
    if N:
        k,nm=o['storms'][0]; k=k if N>1 else o['storms'][0][0]; put('hurricane',33,max(36,min(60,k*.514*.88)),hr,(q(tm[hr],25),q(tm[hr],95)),sector=w,veer=[20,30],precipitation=[25,round(min(100,max(50,R.max()/4)),1)],storms=f'{N} since 1980 within 150 km, strongest {nm.title()}')
    elif s in OPEN: put('hurricane',33,45,st,(0,8),sector=b,veer=[20,30],precipitation=[4,15],storms='winter storms, e.g. New Year 1992: 45 m/s mean at the outer lighthouses')
    else: no('hurricane','no storm of hurricane strength within 150 km since 1980')
    return s,dict(climate=zone(s),types=out),lf,[round(x) for x in fe]
if __name__=='__main__':
    with Pool(8) as p: r=p.map(do,named(),chunksize=1)
    r=[(a,json.loads(json.dumps(b,default=float)),float(c),d) for a,b,c,d in r];
    FILE=R+'weather/sites.yaml'; ALL=yaml.safe_load(open(FILE))['sites'] if os.path.exists(FILE) else {}; ALL.update({a:b for a,b,_,_ in r})     # other sites stay as they are
    HEAD='''# Weather model of each location, on top of profiles.yaml (WEATHERGEN 5.5).
#
# A location listed here gets its own magnitudes, temperatures and wind direction, and its samples lie at
# random points at sea. A location that is not listed (sg/singapore, tk/turkeli, global/atlantic) uses
# profiles.yaml alone, as before. Units as there: wind m/s, waves Hs m, precipitation mm/h, temperature C.
# wind_from is where the wind comes from. viable: false marks weather that does not occur at the location.
#
# How the values were derived
#   wind, rain, temperature  NASA POWER (MERRA-2), daily 2015-2024: the days that fit the type. Where the
#                            0.5 degree cell is land, wind is raised to the over-water value (SPM ratio)
#                            At ca/vancouver, us/seattle and us/charleston the wind is that of a measuring station
#                            (docs/location-enrichment/stations.json); the cell hides their gales
#   waves                    computed from the wind and the fetch to the nearest land (JONSWAP; Natural Earth
#                            coastline, at most 300 km), not measured; depth and swell are not included
#   hurricane                IBTrACS v04r01: storms of 64 kt or more within 150 km since 1980
#   snow                     at least 0.5 days a year with precipitation, a minimum of 1 C or less, a mean of 3 C or less
#   wind, highsea            wind needs an hourly mean of 13.9 m/s (Beaufort 7); highsea also waves of 2.5 m (Douglas 5)
#   heavy rain per hour      the wettest day of the ten years falling in 6 hours; a grid average, so cloudbursts are higher
# Not checked against data: how often fog occurs, current speeds, visibility and humidity (profiles.yaml).
'''
    with open(FILE,'w') as h:
        h.write(HEAD+'sites:\n')
        for s,m in ALL.items():
            h.write(f"  {s}:\n    climate: {m['climate']}\n    types:\n")
            for n in P0: h.write(f"      {n+':':11}"+yaml.safe_dump(m['types'][n],default_flow_style=True,width=1000,sort_keys=False).strip()+'\n')
    for s,m,lf,fe in r:
        t=m['types']; f=lambda n:'--' if t[n].get('viable') is False else f"{t[n]['wind'][0]:g}-{t[n]['wind'][1]:g}/{t[n]['waves'][0]:.1f}-{t[n]['waves'][1]:.1f}"
        print(f'{s:18} land {lf:.1f} F {max(fe):3} | '+' '.join(f'{n[:5]} {f(n)}' for n in('cloudy','heavyrain','snow','wind','highsea','hurricane')))
