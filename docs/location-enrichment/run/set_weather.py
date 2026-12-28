# Gives each case of a prepared run folder one of its site's own weather types, spread evenly. set_weather.py <output folder of make_runs.sh>
import sys,os,re,yaml,collections
D=sys.argv[1]; ROOT=os.environ.get('COS_ROOT') or os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)),'..','..','..'))
M=yaml.safe_load(open(ROOT+'/config/weather/sites.yaml'))['sites']; n=collections.Counter(); out=[]
for l in open(D+'/runs.tsv'):
    d,s,c=l.rstrip('\n').split('\t'); s='/'.join(s.split('/')[:2]); ok=[w for w,t in M[s]['types'].items() if t.get('viable',True) and w!='clearsky']
    w=min(ok,key=lambda w:(n[w],w)); n[w]+=1; t=re.sub(r'(?m)^WEATHER=.*',f'WEATHER={w}',open(d+'/cos.ini').read()); assert f'WEATHER={w}' in t; open(d+'/cos.ini','w').write(t)
    out.append('\t'.join((d,f'{s}/{w}',re.sub(r'case\.sh (\d+) (\d+)',lambda m:f'case.sh {int(m[1])+400} {int(m[2])+400}',c))))     # other ports than a traffic run beside it
open(D+'/runs.tsv','w').write('\n'.join(out)+'\n'); print(dict(n))
