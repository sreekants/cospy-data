# Lists ships that did not move, lie on land or leave the map. moves_report.py <output folder of run/make_runs.sh>
import json,glob,sys
tot=0; done=set()
for f in sorted(glob.glob(sys.argv[1]+'/*/moves.json')):
    j=json.load(open(f)); done.add(j['site'])
    for n,b,d,l,o,p in j['ships']:
        tot+=1
        if 'Anchored' in b: 
            if d>30: print(j['site'],n,'anchored but moved',d)
            if l>0: print(j['site'],n,'anchored on land',p)
            continue
        if 'NavalFleet' in b: continue
        if d<20: print(j['site'],n,b[-40:],'did not move',d,p)
        if l>.05: print(j['site'],n,'on land',l,p)
        if o>.05: print(j['site'],n,'outside',o,p)
print(tot,'ships',len(done),'sites:',' '.join(sorted(done)))
