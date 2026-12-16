#!/usr/bin/env bash
# Offline test of the four observed fields. Only writes to a new scratch directory.
set -euo pipefail
export PYTHONDONTWRITEBYTECODE=1 OPENBLAS_NUM_THREADS=1
H=$(realpath "$(dirname "$0")")
T=$(mktemp -d)
trap 'rm -rf -- "$T"' EXIT
for seed in 2027808484 1168653571 1541067307 2027109451; do
    node "$H/replay.cjs" "$H/readings/$seed-humidity.json.gz" "$T/$seed.json"
done
python "$H/audit.py" "$T"
python "$H/controls.py" "$T"
for name in journal.json cohorts.csv interventions.csv; do cmp "$T/$name" "$H/$name"; done
echo 'All saved results reproduced.'
