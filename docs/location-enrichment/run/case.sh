#!/bin/bash
# Runs the simulation whose cos.ini is in the current folder:  case.sh <rpc-port> <bridge-port> [seconds of wall clock]
command -v module >/dev/null && module load Python/3.12.3-GCCcore-13.3.0
export COS_ROOT=${COS_ROOT:-$HOME/projects/cos-data}
export COS_CONFIG=$COS_ROOT/config
COS_SRC=${COS_SRC:-$HOME/projects/cospy}
export PYTHONPATH=$COS_SRC/src PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
PY=${PY:-/cluster/work/$USER/venv-cos312/bin/python}
here=$PWD
cd $COS_ROOT
env --default-signal=INT timeout -s INT -k 60 ${3:-600} $PY $COS_SRC/apps/coslaunch/coslaunch.py --config $here/cos.ini -port $1 -bridge $2 > $here/out.log 2>&1
rc=$?
# Good when it ended at the tick limit, or was stopped by the clock (124) and shut down cleanly,
# in both cases without load or port failures
grep -qE 'Failed|Traceback|Address already in use' $here/out.log && exit 1
grep -q 'Risk records written' $here/out.log || exit 1
[ $rc = 124 ] && [ -n "$3" ] && exit 0
[ $rc = 0 ] && grep -q 'duration of' $here/out.log
