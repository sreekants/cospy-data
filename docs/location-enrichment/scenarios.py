# Disables the weather types that sites.yaml marks viable: false, in each site's scenarios.yaml. scenarios.py <cc/loc> ...
# A site: or traffic: entry and the notes already in the file are kept; the weather list is replaced.
import yaml
from common import *
M=yaml.safe_load(open(R+'weather/sites.yaml'))['sites']; q=lambda r:"'"+str(r).replace("'","''")+"'"
HEAD='''# Scenarios of this location that must not run (MAPGEN, "Disabled scenarios"). coslaunch stops with the
# reason, and -list and the sweeps leave them out. Delete a line to enable it again.
'''
for s in named():
    f=f'{R}simulation/{s}/scenarios.yaml'; old=(yaml.safe_load(open(f)) or {}) if os.path.exists(f) else {}; d=old.get('disabled') or {}
    off={n:t['reason'] for n,t in M[s]['types'].items() if t.get('viable') is False}; b=HEAD
    if off or d.get('site') or d.get('traffic'): b+='disabled:\n'
    if d.get('site'): b+=f"  site: {q(d['site'])}\n"
    for k,v in (('weather',off),('traffic',d.get('traffic') or {})):
        if v: b+=f'  {k}:\n'+''.join(f'    {n+":":11}{q(r)}\n' for n,r in v.items())
    if old.get('notes'): b+='notes:\n'+''.join(f'  - {q(n)}\n' for n in old['notes'])
    if b!=HEAD: open(f,'w').write(b)
    print(s,'disabled:',' '.join(off) or 'none')
