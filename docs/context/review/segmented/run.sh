#!/usr/bin/env bash
# From the repository root, after replaying H. Input and archive directories.
set -eu
D=$1
A=$2
R=docs/context/review/segmented
N=${NODE:-node}
mkdir -p "$D/i"
"$N" "$R/check.cjs" "$D"
for i in 0 1 2 3 4 5
do
  "$N" "$R/world.cjs" "$D" "$i" grid
  python3 "$R/project.py" "$D" "$A" "$i"
  "$N" "$R/world.cjs" "$D" "$i"
done
"$N" "$R/audit.cjs" "$D"
python3 "$R/atlas.py" "$D/i"
