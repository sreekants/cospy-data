one(){ IFS=$'\t' read -r d s c <<<"$1"; t=$SECONDS; cd $d; bash -c "$c" </dev/null > run.log 2>&1; echo "rc=$? $((SECONDS-t))s ${d#*othersites/} ${s%%/ldta*}"; }; export -f one
tr '\n' '\0' | xargs -0 -P $1 -I{} bash -c 'one "$1"' _ {}
