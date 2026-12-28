#!/bin/bash
# Stand-in for the external generator:  make_runs.sh <output-folder> [simulated seconds] [wall seconds]; SPECS overrides the scenarios
# STEP=1 simulated s per tick (2 is faster but shifts SB-MPC and COLREG results), PAUSE=0 wall s between ticks, LOCKSTEP=30 simulated s between risk assessments (LOCKSTEP= off)
# As before December 2026: PAUSE=0.03 LOCKSTEP=10. STEP and PAUSE need cospy with [ProcessManager] Pause
# VARIANT=spmpc|decel gives each Imazu own ship that avoidance profile; harbour runs are unchanged unless OWN names their own ship
out=$(mkdir -p "$1" && realpath "$1"); STEP=${STEP:-1} PAUSE=${PAUSE:-0} LOCKSTEP=${LOCKSTEP-30}
ticks=$(awk "BEGIN{print int(${2:-600}/$STEP + 0.5)}")
here=$(dirname "$(realpath "$0")")
cfg=${COS_ROOT:-$HOME/projects/cos-data}/config
: > $out/runs.tsv
i=0
case "$VARIANT" in "") case_no=0; base=0 ;; spmpc) case_no=1; base=100 ;; decel) case_no=2; base=200 ;; *) echo "unknown VARIANT $VARIANT" >&2; exit 1 ;; esac
if [ -z "$SPECS" ]; then
	SPECS="no/trondheim:ldta,fleet sg/singapore:ldta,fleet"
	for n in $(seq -w 1 22); do SPECS="$SPECS global/atlantic:imazu$n"; done
fi
for spec in $SPECS; do
	site=${spec%%:*} traffic=${spec#*:}
	d=$out/case$i
	mkdir -p $d/data
	cp $cfg/data/maritime.s3db $d/data/
	ln -sfn $cfg/simulation $d/simulation
	sed -e "s|^RunCycles=.*|RunCycles=$ticks\nDeltaT=1\nSpeedUp=$STEP\nPause=$PAUSE|" -e "s|^TRAFFIC=.*|TRAFFIC=$traffic|" \
	    -e "s|^DB=\$(COS_ROOT)/config |DB=$d |" -e "s|^LogFile=.*|LogFile=$d/syslog.s3db|" \
	    -e "s|^MetricsFile=.*|MetricsFile=$d/metrics.s3db|" $cfg/simulation/$site/cos.ini > $d/cos.ini
	sed -i "s|^CASE=.*|CASE=$case_no|" $d/cos.ini
	own=
	[[ $traffic == imazu* ]] && own=IMAZU${traffic#imazu}-OS
	[[ $traffic != imazu* ]] && own=$OWN
	if [ -n "$VARIANT" ] && [ -n "$own" ]; then
		${PY:-python3} $here/own.py $cfg $d $site "$own" $VARIANT || exit 1
		sed -i "s|^SIMULATION=.*|SIMULATION=$d/site|" $d/cos.ini
	fi
	if [ -n "$TRANSIT_X" ] && [ $site = sg/singapore ]; then
		${PY:-python3} $here/traffic.py $cfg $d $TRANSIT_X || exit 1
		sed -i "s|^SIMULATION=.*|SIMULATION=$d/site|" $d/cos.ini
	fi
	if [ -n "$LOCKSTEP" ]; then		# Rules in step with the ships; examiners every $LOCKSTEP simulated s
		sed -i 's/^Affinity=.*/Affinity=All:Subsystem,Environment,Signals,Actors,NetworkServices,Rules,Monitors/' $d/cos.ini
		for y in rules.examiner rules.risk; do
			sed "s/sample\.frequency=1\b/sample.frequency=$LOCKSTEP/" $cfg/$y.yaml > $d/$y.yaml
			sed -i "s|=\$(CONFIG)/$y.yaml|=$d/$y.yaml|" $d/cos.ini
		done
	fi
	if [ -n "$OWN_ONLY" ]; then		# Assess and record the own ship only (undertest.yaml beside this script)
		cp $here/undertest.yaml $d/
		sed "s|file=\$(SIMULATION)/undertest.yaml|file=$d/undertest.yaml|" $cfg/rules.assurance.yaml > $d/rules.assurance.yaml
		sed -i "s|=\$(CONFIG)/rules.assurance.yaml|=$d/rules.assurance.yaml|" $d/cos.ini
	fi
	printf '%s\t%s\t%s\n' $d "$site/$traffic" "$here/case.sh $((6000+base+2*i)) $((9000+base+i))${3:+ $3}" >> $out/runs.tsv
	i=$((i+1))
done
