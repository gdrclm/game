#!/usr/bin/env bash
# Explicit stand-alone lab. Full takes L input D and two empty scratch directories.
set -euo pipefail
export OPENBLAS_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1
unset L_VOLATILITY
B=$(realpath "$(dirname "$0")")
R=$(realpath "$B/..")
M=$R/planetary
V=$R/vertical-exchange
export PYTHONPATH="$B:$M:$V:$R/air-balance:${PYTHONPATH:-}"
python -c 'assert __debug__; import sys; sys.exit(not __debug__)'
bash "$M/check.sh"
python "$B/strategy_check.py" | cmp - "$B/strategy_check.json"
python "$B/band.py" | cmp - "$B/band.json"
node "$B/observations.test.cjs" | cmp - "$B/observations.test.json"
if [[ $# == 0 ]]; then exit 0; fi
D=$(realpath "${1:?L source root}")
T=$(realpath "${2:?Atlas-1 scratch}")
U=$(realpath "${3:?Atlas-2 scratch}")
mode=${4:-full}
[[ $D != "$T" && $U != "$T" && $D != "$U" && ( $mode == full || $mode == verify ) ]]
idx=(0 1 2 3)
if [[ $mode == full ]]; then
    [[ ! -e $T/initial.npz && ! -e $T/planet && ! -e $U/joint && ! -e $U/axis ]]
    python "$V/pin.py" "$D" "$T" | cmp - "$V/evidence/profile.json"
    python "$M/planet_run.py" "$D" "$T" planet "${idx[@]}" | tee "$U/previous.log"
    bash "$B/axis_check.sh" "$D" "$U/axis" > "$U/axis.json"
fi
for f in "$M/evidence/planet/"*.json; do cmp "$f" "$T/planet/$(basename "$f")"; done
python "$M/cloud_check.py" "$D" "$T" | cmp - "$M/cloud.json"
python "$M/geography.py" "$D" "${idx[@]}" > "$U/original.jsonl"
python "$B/axis_check.py" "$D" "$U/axis" | cmp - "$B/axis_check.json"
cmp "$U/axis.json" "$B/axis_check.json"
python "$B/geology_check.py" "$D" | cmp - "$B/geology.json"
python "$B/basin_check.py" "$D" "$T" | cmp - "$B/basin.json"
python "$B/weather_check.py" "$D" "$T" | cmp - "$B/weather.json"
echo 'Verified Atlas-1, axis, geology, basins and weather'
if [[ $mode == full ]]; then
    for m in joint repeat half closed wind warmFall; do
        roots=(0)
        if [[ $m == joint || $m == repeat ]]; then roots=("${idx[@]}"); fi
        python "$B/joint.py" "$D" "$U" "$m" "${roots[@]}" | tee "$U/$m.log"
    done
fi
python "$B/basin_joint.py" "$U" | cmp - "$B/basin_joint.json"
for m in joint repeat; do
    python "$B/strategy_run.py" "$D" "$U" "$m" "${idx[@]}"
    for seed in 2027808484 1168653571 1541067307 2027109451; do
        python "$B/observations.py" "$U/$m/$seed.npz" > "$U/$m/$seed-owners.json"
        for suffix in '' -owners -strategy; do
            cmp "$B/evidence/$seed$suffix.json" "$U/$m/$seed$suffix.json"
        done
    done
done
python "$B/comparison.py" "$T" "$U" | cmp - "$B/evidence/comparison.json"
python "$B/figures.py" "$D" "$T" "$U"
cmp "$U/atlas.pdf" "$B/atlas.pdf"
echo 'worldgen-v1-06a2m-atlas-2 verified'
