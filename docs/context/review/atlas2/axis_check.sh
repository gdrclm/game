#!/usr/bin/env bash
# Isolated downstream L control. Originals and Atlas-2 checkpoints are read-only.
set -euo pipefail
A=$(realpath "$(dirname "$0")")
D=$(realpath "${1:?pass original L directory}")
target="${2:?pass a fresh scratch directory}"
mkdir -p "$(dirname "$target")"
mkdir "$target"
scratch=$(realpath "$target")
dest="$scratch/causal-slip"
mkdir -p "$dest"/{i,j}
seed=2027808484
cp "$D/$seed-origin.npz" "$D/causal$seed-stocks.json" "$scratch/"
cp "$D/causal-slip/$seed-"*.json "$dest/"
cp "$D/causal-slip/i/$seed-checks.json" "$dest/i/"
L_VOLATILITY=intervene node "$A/../procedural/lab.cjs" "$dest" 0 full >&2
python "$A/axis_check.py" "$D" "$scratch"
