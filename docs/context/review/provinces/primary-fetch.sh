#!/usr/bin/env bash
# Fetch only sources needed for the K4 primary-evidence audit.
set -euo pipefail
out=${1:?working directory}
directory=$(dirname "$0")
mkdir -p "$out"
python - "$directory/primary-inputs.json" <<'PY' | while IFS=$'\t' read -r name url; do
import json
import sys
from urllib.parse import quote

with open(sys.argv[1]) as stream:
    for source in json.load(stream):
        print(source['file'], quote(source['url'], safe=':/?=&%'), sep='\t')
PY
    curl -fsSL --retry 2 --retry-delay 2 --max-time 30 "$url" -o "$out/$name"
done
