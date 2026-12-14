#!/usr/bin/env bash
# Run from repository root with the archived UCSD grids in $1.
set -euo pipefail
D=${1:?working directory}
R=docs/context/review
I=$R/segmented
J=$R/inheritance
export OPENBLAS_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1
mkdir -p "$D"/{i,j,jr/i,jr/j}
cmp "$R/local-material/registry.json" "$D/registry.json"
cp "$I/checks.json" "$D/i/"
for i in {0..5}; do
    seed=$(node -p "require('./$R/local-material/registry.json')[$i].seed")
    node -p "JSON.stringify(require('./$I/$seed-result.json').regional.grid)" > "$D/i/$seed-grid.json"
    python "$I/project.py" "$D" "$D" "$i"
    node "$J/replay.cjs" "$D" "$i"
    cp "$D/i/$seed".{bin,json.gz} "$D/i/$seed-proof.json" "$I/checks.json" "$D/jr/i/"
    cp "$D/j/$seed-capture.json" "$D/jr/j/"
    cp "$D/$seed"-{registry,input}.json "$D/jr/"
    node "$J/variant.cjs" "$D/jr" "$i" variant
done
python "$J/verify.py" "$D"
