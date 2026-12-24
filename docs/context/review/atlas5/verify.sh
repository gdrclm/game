#!/usr/bin/env bash
# No generation and no CI. Requires the records and measurements listed in CHECKPOINT.md.
set -euo pipefail
J=docs/context/review/atlas5
E=$J/evidence
python "$J/confirm5.py" | cmp - "$E/confirm.json"
if [[ ${1:-} == evidence && $# == 1 ]]; then
    echo 'Atlas-5 stored evidence consistent'
    exit 0
fi
Q=${1:?Atlas-5 scratch directory}
Y=${2:?Atlas-4 scratch directory}
cmp "$Q/replay-controls.json" "$E/inputs/replay-controls.json"
for s in 1541067307 2027109451 1383485514 2221710166 2652135416 32621092 1374922973 1529702797; do
    cmp "$Q/cert/$s.json" "$E/inputs/$s.json"
done
node "$J/water_test5.cjs" "$Q"/projection/cosine-1/{1168653571,1374922973,1383485514,1529702797,1541067307,2027109451,2027808484,2221710166,2652135416,32621092}-input.json | cmp - "$E/wtest-ten.json"
python "$J/join5.py" "$Q" "$Y" | cmp - "$E/ten.json"
python "$J/trace5.py" "$Q" "$Y" | cmp - "$E/trace5.json"
python "$J/wire5.py" "$Q" | cmp - "$E/wire-ten.json"
echo 'Atlas-5 saved outputs, source reductions, and read-only handoff verified'
