#!/usr/bin/env bash
# Reconstruct uncommitted physical arrays, not a new fit. D already holds L.
set -euo pipefail
export OPENBLAS_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1
unset L_VOLATILITY
R=$(realpath "$(dirname "$0")/..")
D=$(realpath "$1")
T=$(realpath "$2")
mkdir -p "$T/base"
for i in 0 1 2 3; do
    python "$R/water-cycle/worlds.py" "$D/causal-slip" "$T/base" "$i"
    python "$R/air-balance/experiment.py" "$D" "$T" wall "$i"
done
for f in "$T"/wall/*[0-9].json; do cmp "$f" "$R/air-balance/evidence/wall/$(basename "$f")"; done
for i in 0 1; do
    node "$R/air-balance/partial.cjs" "$D" "$T/wall" "$T/historical" "$i"
done
