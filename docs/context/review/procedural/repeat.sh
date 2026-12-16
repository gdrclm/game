#!/usr/bin/env bash
set -euo pipefail
L=$(dirname "$0")
D=$(realpath "$1")
seed=2027808484
for tag in axis replay; do
    dest="$D/$tag/causal-slip"
    mkdir -p "$dest"/{i,j}
    cp "$D/$seed-origin.npz" "$D/causal$seed-stocks.json" "$D/$tag/"
    cp "$D/causal-slip/$seed-"*.json "$dest/"
    cp "$D/causal-slip/i/$seed-checks.json" "$dest/i/"
    if [[ $tag == axis ]]; then
        L_VOLATILITY=intervene node "$L/lab.cjs" "$dest" 0 full
    else
        node "$L/lab.cjs" "$dest" 0 full
        for key in result natural evidence proof maps; do
            cmp "$dest/i/$seed-$key.json" "$D/causal-slip/i/$seed-$key.json"
        done
    fi
done
