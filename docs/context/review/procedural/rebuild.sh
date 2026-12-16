#!/usr/bin/env bash
# Use a dedicated scratch directory with the two verified archives.
set -euo pipefail
export OPENBLAS_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1
L=$(realpath "$(dirname "$0")")
D=$(realpath "${1:?pass the directory with both CRUST1 archives}")
node "$L/../provinces/keys.cjs" > "$D/keys.json"
cmp "$L/../provinces/keys.json" "$D/keys.json"
for i in {0..3}; do
    python "$L/precursor.py" "$D" "$i"
    for variant in base slip; do
        node "$L/lab.cjs" "$D/causal-$variant" "$i" pre
    done
done
for test in verify check fragments; do
    case "$test" in
        verify) report=lineage ;;
        check) report=determinism ;;
        fragments) report=fragments ;;
    esac
    python "$L/$test.py" "$D" > "$D/$report.json"
    cmp "$L/$report.json" "$D/$report.json"
done
for file in "$L"/*.parents.gz; do
    cmp <(gzip -dc "$file") <(gzip -dc "$D/$(basename "$file")")
done
if [[ ${2:-full} == pre ]]; then exit 0; fi
node "$L/lab.cjs" "$D/causal-base" 0 full
for i in {0..3}; do node "$L/lab.cjs" "$D/causal-slip" "$i" full; done
bash "$L/repeat.sh" "$D"
python "$L/results.py" "$D" > "$D/results.json"
cmp "$L/results.json" "$D/results.json"
python "$L/atlas.py" "$D"
