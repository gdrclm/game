#!/usr/bin/env bash
# Usage: compare.sh original/causal-slip traced/causal-slip
set -euo pipefail
A=$(realpath "$1")
B=$(realpath "$2")
test "$A" != "$B"
for seed in 2027808484 1168653571 1541067307 2027109451; do
    for name in result natural evidence proof maps; do
        part=i/$seed-$name.json
        cmp "$A/$part" "$B/$part"
    done
    cmp "$A/i/$seed.f32" "$B/i/$seed.f32"
    echo "matched $seed"
done
