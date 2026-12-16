#!/usr/bin/env bash
# Additional K4 sources only. Use alongside fetch.sh in a private working directory.
set -euo pipefail
D=${1:?working directory}
mkdir -p "$D"
python - "$(dirname "$0")/reconstruction-inputs.json" <<'PY' | while read -r name url; do
import json, sys
for source in json.load(open(sys.argv[1])):
    print(source['file'], source['url'])
PY
    curl -fsSL --retry 2 "$url" -o "$D/$name"
done
