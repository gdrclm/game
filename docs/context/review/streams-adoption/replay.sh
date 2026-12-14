#!/usr/bin/env bash
set -euo pipefail
s=docs/context/review/causal-streams
node "$s/verify.cjs"
node tests/worldgen-v1-selection.cjs
for name in addresses description compatibility; do
    node "$s/$name.cjs" | cmp - "$s/$name.json"
    echo "$name OK"
done
node "$s/../canon-propagation/check.cjs" --check
node "$s/history.cjs" | cmp - "$s/history.jsonl"
echo 'C3 history OK'
for seed in 2027808484 1168653571 42 3224355349; do
    node "$s/probe.cjs" "$seed"
done | cmp - "$s/interventions.jsonl"
echo '32/32 records match'
