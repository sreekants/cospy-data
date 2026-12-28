# Ships loaded at ldta and hdta against the target. Read-only. count.py <cc/loc> ...
import re,sqlite3
from common import *
from hdta import T,present
def act(s,lv):
    n=0
    for b,st in sqlite3.connect(f'file:{R}simulation/{s}/vessel.s3db?mode=ro',uri=True).execute("select behavior,settings from vessels where enabled=1"):
        t=re.search(r'scenario=(\S+)',st or ''); b=b or ''
        if not b or 'NavalFleet' in b or (t and lv not in t[1].split(',')): continue
        q=re.search(r'count=(\d+)',st or ''); n+=int(q[1]) if q else 1
    return n
for s in named(): a=act(s,'hdta'); w=max(T[s],present(s)); print(f"{s:18} ldta {act(s,'ldta'):4} hdta {a:4} wanted {w:4} {'OK' if a==w else 'OFF TARGET'}")
