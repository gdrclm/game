#!/usr/bin/env bash
# Run from the repository root with unoptimized Python.
set -euo pipefail
export OPENBLAS_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1
unset L_VOLATILITY
V=$(realpath "$(dirname "$0")")
E=$V/evidence
python -c 'import sys; sys.exit(not __debug__)'
python "$V/negative.py"
PYTHONPATH="$V:${PYTHONPATH:-}" python -c 'from local import tests; assert tests()==tests()'
node "$V/test.cjs" | cmp - "$E/contract.json"
node "$V/../streams-adoption/versions.cjs" | cmp - "$V/../streams-adoption/versions.json"
if [[ $# == 0 ]]; then exit 0; fi
D=$(realpath "${1:?original L source root}")
T=$(realpath "${2:?dedicated output directory}")
[[ $D != "$T" ]]
mode=${3:-full}
[[ $mode == full || $mode == verify ]]
if [[ $mode == full ]]; then
    [[ ! -e $T/initial.npz && ! -e $T/wall ]]
    python "$V/pin.py" "$D" "$T" | cmp - "$E/profile.json"
fi
python "$V/local.py" "$D" "$T" | cmp - "$E/local.json"
python "$V/topology.py" "$D" | cmp - "$E/topology.json"
if [[ $mode == full ]]; then
    bash "$V/reference.sh" "$D" "$T"
    for m in wall fast slow half seam repeat; do
        indices=(0 1 2 3)
        if [[ $m == fast || $m == slow ]]; then indices=(0); fi
        python "$V/worlds_lab.py" "$D" "$T" "$m" "${indices[@]}"
    done
    for m in wall repeat; do python "$V/publish.py" "$T" "$m" 0 1 2 3; done
fi
node "$V/preflight.cjs" "$T" 0 1 2 3
for m in wall fast slow half seam; do
    for f in "$E/$m"/*.json; do cmp "$f" "$T/$m-v/$(basename "$f")"; done
done
python "$V/check_seasons.py" "$T" | cmp - "$E/comparison.json"
if [[ $mode == full ]]; then
    for i in 0 1; do
        node -r "$V/handoff.cjs" "$V/../air-balance/partial.cjs" "$D" "$T/wall" "$T/traced" "$i"
    done
fi
for f in "$E"/*-handoff.json; do cmp "$f" "$T/published/$(basename "$f")"; done
python "$V/audit.py" "$D" "$T" | cmp - "$E/audit.json"
mkdir -p "$T/figures"
python "$V/charts.py" "$T" "$T/figures"
for p in section rain storage; do cmp "$T/figures/$p.png" "$V/$p.png"; done
echo 'Verified four fixed inputs and two historical export/import pairs'
