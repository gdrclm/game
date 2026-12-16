#!/usr/bin/env bash
# Run from the repository root with assertions enabled.
set -euo pipefail
export OPENBLAS_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1
W=$(realpath "$(dirname "$0")")
for k in b c d; do python "$W/test_$k.py" | cmp - "$W/$k.json"; done
node "$W/../provinces/keys.cjs" | cmp - "$W/../provinces/keys.json"
if [[ $# == 0 ]]; then exit 0; fi
D=$(realpath "${1:?L source root}")
T=$(realpath "${2:?empty scratch root}")
R=$(realpath "${3:-$D}")
[[ $T != "$D" && $T != "$R" && -z ${L_VOLATILITY:-} ]]
mkdir "$T/data" "$T/replay" "$T/pass" "$T/retest"
for i in {0..3}; do
    python "$W/worlds.py" "$D/causal-slip" "$T/data" "$i"
    python "$W/worlds.py" "$R/causal-slip" "$T/replay" "$i"
    python "$W/stability.py" "$D/causal-slip" "$T/data" "$i" > "$T/ext$i.json"
done
python - "$T" "$W" <<'PY'
import sys,json
from pathlib import Path
t,w=map(Path,sys.argv[1:])
assert [json.loads((t/f'ext{i}.json').read_bytes()) for i in range(4)]==json.loads((w/'evidence/stability.json').read_bytes())
PY
python "$W/convergence.py" "$D/causal-slip" "$T/data" | cmp - "$W/evidence/convergence.json"
python "$W/stale.py" "$T/data" "$D"
for i in {0..3}; do node "$W/integrate.cjs" "$D" "$T/data" "$T/pass" "$i"; done
python "$W/report.py" "$D" "$T" | cmp - "$W/evidence/integration.json"
for i in 0 1; do node "$W/integrate.cjs" "$R" "$T/replay" "$T/retest" "$i"; done
for seed in 2027808484 1168653571; do
    for key in phase passes result natural evidence; do
        cmp "$T"/{pass,retest}/causal-slip/i/"$seed-$key.json"
    done
done
node "$W/history.cjs" | cmp - "$W/evidence/history.jsonl"
python "$W/maps.py" "$T/data" "$T"
