#!/usr/bin/env bash
# From the repository root. Tests require normal Python (no -O).
set -euo pipefail
export OPENBLAS_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1
unset L_VOLATILITY
A=$(realpath "$(dirname "$0")")
W=$(realpath "$A/../water-cycle")
E=$A/evidence
bash "$W/check.sh"
python "$A/controls.py" | cmp - "$E/controls.json"
if [[ $# == 0 ]]; then exit 0; fi
D=$(realpath "${1:?original L source root}")
T=$(realpath "${2:?empty output folder}")
[[ $D != "$T" ]]
if [[ ${3:-full} != verify ]]; then
    mkdir "$T/base"
    for i in {0..3}; do python "$W/worlds.py" "$D/causal-slip" "$T/base" "$i"; done
fi
for f in "$T"/base/*[0-9].json; do cmp "$f" "$W/evidence/$(basename "$f")"; done
python "$W/convergence.py" "$D/causal-slip" "$T/base" | cmp - "$W/evidence/convergence.json"
for mode in wall half seam replay; do
    if [[ ${3:-full} != verify ]]; then
        python "$A/experiment.py" "$D" "$T" "$mode" 0 1 2 3
    fi
    if [[ $mode != replay ]]; then
        for f in "$E/$mode"/*.json; do cmp "$f" "$T/$mode/$(basename "$f")"; done
    fi
done
python "$A/masks.py" "$T" | cmp - "$E/masks.json"
python "$A/diagnose.py" "$D" "$T" | cmp - "$E/diagnose.json"
python "$A/verify.py" "$T" | cmp - "$E/replay.json"
python "$A/negative.py" "$D" "$T"
for i in {0..3}; do
    node "$A/partial.cjs" "$D" "$T/wall" "$T/pass" "$i" "${3:-full}"
done
python "$A/compare.py" "$D" "$T" | cmp - "$E/integration.json"
python "$A/atlas.py" "$T" "$T"
