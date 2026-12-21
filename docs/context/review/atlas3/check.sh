#!/usr/bin/env bash
# Stand-alone lab. No use of selection or of the canonical world writer.
set -euo pipefail
export OPENBLAS_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1
unset L_VOLATILITY
H=$(realpath "$(dirname "$0")")
R=$(realpath "$H/..")
B=$R/atlas2
E=$H/evidence
export PYTHONPATH="$H:$B:$R/planetary:$R/vertical-exchange:$R/air-balance:${PYTHONPATH:-}"
python -c 'import sys; sys.exit(not __debug__)'
node "$H/observations.test.cjs" | cmp - "$E/test.json"
node "$H/contract.cjs" | cmp - "$E/contract.json"
python "$B/band.py" | cmp - "$B/band.json"
if [[ $# == 0 ]]; then exit 0; fi
D=$(realpath "${1:?L stock}")
T=$(realpath "${2:?Atlas-1 replay}")
U=$(realpath "${3:?Atlas-2 replay}")
X=$(realpath "${4:?Atlas-3 scratch}")
mode=${5:-full}
[[ $X != "$D" && $X != "$T" && $X != "$U" && ( $mode == full || $mode == verify ) ]]
for f in "$U"/joint/*.json;do cmp "$f" "$B/evidence/$(basename "$f")";done
python "$H/ancestors.py" "$D" | cmp - "$E/ancestors.json"
python "$H/experiments.py" "$D" "$T" | cmp - "$E/experiments.json"
echo 'Verified intervention controls, ancestry, operator and resolution trials'
if [[ $mode == full ]];then
    [[ ! -e $X/joint && ! -e $X/repeat ]]
    for m in joint repeat;do
        python "$H/world.py" "$D" "$X" "$m" 0 1 2 3 | tee "$X/$m.log"
    done
    for m in off wind half warmFall;do
        python "$H/world.py" "$D" "$X" "$m" 0 | tee "$X/$m.log"
    done
fi
python "$B/basin_joint.py" "$X" | cmp - "$E/basins.json"
python "$H/links.py" "$D" "$U" "$X" 0 1 2 3
for m in joint repeat;do
    for s in 2027808484 1168653571 1541067307 2027109451;do
        python "$H/intake.py" "$X/$m/$s.npz" > "$X/$m/$s-owners.json"
        for k in '' -links -owners;do cmp "$X/$m/$s$k.json" "$E/$s$k.json";done
        cmp "$X/$m/$s-events.npz" "$E/$s-events.npz"
    done
done
python "$H/contrast.py" "$U" "$X" > "$X/comparison.json"
cmp "$X/comparison.json" "$E/comparison.json"
python "$H/pages.py" "$D" "$U" "$X"
cmp "$X/atlas.pdf" "$H/atlas.pdf"
echo 'worldgen-v1-06a2m-atlas-3 verified'
