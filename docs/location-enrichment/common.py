# Shared paths and guards of the location enrichment tools (../location-enrichment.md).
#   COS_DATA     cos-data root (default: two folders above this file)
#   ENRICH_WORK  folder for downloads and intermediate files (required; keep it outside git)
import os, sys
HERE	= os.path.dirname(os.path.abspath(__file__))
ROOT	= os.path.abspath(os.environ.get('COS_DATA') or os.path.join(HERE, '..', '..'))
R		= ROOT + '/config/'
SKILLS	= ROOT + '/.claude/skills/'
FROZEN	= {'sg/singapore', 'tk/turkeli', 'global/atlantic', 'po/gdansk-coverage'}	# never written by any tool here
UA		= {'User-Agent': 'mapgen-build/1.0'}			# generic on purpose: no name, project or address
sys.dont_write_bytecode = True
for k in ('OMP_NUM_THREADS', 'OPENBLAS_NUM_THREADS'): os.environ.setdefault(k, '1')	# one thread per worker process
if 'ENRICH_WORK' not in os.environ: sys.exit('set ENRICH_WORK to a scratch folder first')
WORK	= os.path.abspath(os.environ['ENRICH_WORK']); os.makedirs(WORK, exist_ok=True); os.chdir(WORK)

def named():
	""" The sites on the command line. Always named one by one, so that no tool rewrites every location by accident """
	L	= [a for a in sys.argv[1:] if '/' in a]
	if not L: sys.exit(f'usage: {os.path.basename(sys.argv[0])} <cc/loc> [<cc/loc> ...]')
	bad	= [s for s in L if s in FROZEN or not os.path.isdir(R + 'simulation/' + s)]
	if bad: sys.exit(f'frozen or unknown: {" ".join(bad)}')
	return L
