#!/usr/bin/env bash
# Explicit lab entry point, never selected by the game. Run from repository root.
set -euo pipefail
export OPENBLAS_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1
unset L_VOLATILITY
M=$(realpath "$(dirname "$0")")
R=$(realpath "$M/..")
V=$R/vertical-exchange
E=$M/evidence
export PYTHONPATH="$V:$R/air-balance:${PYTHONPATH:-}"
python -c 'import sys; sys.exit(not __debug__)'
python "$M/geometry_check.py" | cmp - "$E/geometry.json"
python "$M/geography_check.py" | cmp - "$E/geo-test.json"
node "$M/consumers.test.cjs" | cmp - "$M/consumers.test.json"
node "$R/streams-adoption/versions.cjs" | cmp - "$R/streams-adoption/versions.json"
if [[ $# == 0 ]]; then exit 0; fi
D=$(realpath "${1:?L source directory}")
T=$(realpath "${2:?dedicated scratch directory}")
mode=${3:-full}
[[ $D != "$T" && ( $mode == full || $mode == verify ) ]]
if [[ $mode == full ]]; then
    [[ ! -e $T/initial.npz && ! -e $T/planet ]]
    python "$V/pin.py" "$D" "$T" | cmp - "$V/evidence/profile.json"
fi
python "$V/local.py" "$D" "$T" | cmp - "$V/evidence/local.json"
python "$M/cloud_check.py" "$D" "$T" | cmp - "$M/cloud.json"
python "$M/ablation.py" "$D" "$T" | cmp - "$E/ablation.json"
indices=(0 1 2 3)
if [[ $mode == full ]]; then
    python "$M/control.py" "$D" "$T" "${indices[@]}" | tee "$T/original.log"
    for m in fast planet repeat half; do
        python "$M/planet_run.py" "$D" "$T" "$m" "${indices[@]}" | tee "$T/$m.log"
    done
fi
for m in fast planet half; do
    for f in "$E/$m/"*.json; do cmp "$f" "$T/$m/$(basename "$f")"; done
done
python "$M/bind.py" "$D" "$T" "${indices[@]}"
for f in "$E/bindings/"*.json; do cmp "$f" "$T/bindings/$(basename "$f")"; done
for f in "$T/repeat/"*.npz; do
    python "$M/consumers.py" "$f" "$D/causal-slip" | cmp - "$E/bindings/$(basename "$f" .npz)-planet.json"
done
python "$M/compare.py" "$D" "$T" "${indices[@]}" | cmp - "$E/comparison.json"
python "$M/storage.py" "$T" | cmp - "$E/storage.json"
mkdir -p "$T/figures"
python "$M/atlas.py" "$T" "$T/figures"
for f in rain.png cold.png planet.png atlas.pdf; do cmp "$M/$f" "$T/figures/$f"; done
echo "worldgen-v1-06a2m-atlas-1 verified in isolation"
