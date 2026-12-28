# What each run logged: ended or not, load failures, commonest rule violations. run_report.py <output folder of run/make_runs.sh>
import sqlite3,re,sys,collections,os
D=sys.argv[1]
for l in open(D+'/runs.tsv'):
    d,s,_=l.split('\t')
    if not os.path.exists(d+'/out.log'): continue
    o=open(d+'/out.log',errors='ignore').read()
    f={x[:110] for x in re.findall(r'(Failed[^\n]{0,120})',o) if 'WeatherBuilder' not in x}
    v=[]
    try:
        c=sqlite3.connect(f'file:{d}/data/maritime.workingset.s3db?mode=ro',uri=True)
        v=collections.Counter(c.execute('select concern,clause from fact_violation_assessment').fetchall()).most_common(6)
        tss=[(k,n) for k,n in c.execute("select clause,count(*) from fact_violation_assessment where clause like '%TSS%' or zone like '%TSS%' group by 1")]
    except Exception as e: tss=str(e)
    print(s.split('/ld')[0],'ended' if 'duration of' in o else 'NOT ENDED',f or '','TRACEBACK' if 'Traceback' in o else '',' '.join(f"{a.replace('Violation.','')}/{str(b)[-28:]}={n}" for (a,b),n in v),'| TSS',tss)
