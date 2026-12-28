# Sails each route of routes.json with the ship model's turning circle; prints AGROUND where a turn cuts land. replay.py <cc/loc> ...
import json,sys,os,math
from multiprocessing import Pool
from common import *
os.environ['COS_SCENARIOS']=R; os.environ['SHIPREPAIR_WORK']=WORK+'/shiprepair'; sys.path.insert(0,SKILLS+'shiprepair')
import phase
O=json.load(open('routes.json')); model=phase.ship_model('ship.model=$(CONFIG)/vehicle/ship/container.yaml')
def f(s):
    M=phase.location_map(s); p=[tuple(q) for q in O[s]['pts']]
    return s,phase.replay(M,p,[10.8/O[s]['u']]*len(p),[0]*len(p),model,loop=True,reverse=False)
if __name__=='__main__':
    L=named(); print(model)
    with Pool(12) as P:
        for s,r in P.imap_unordered(f,L):
            if r is not None: print('AGROUND',s,r,O[s]['pts'][r[1]])
    print('replayed',len(L))
