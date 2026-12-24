#!/usr/bin/env bash
# From the repository root, after replay5 + verify5. Set the Atlas-4 environment first.
set -euo pipefail
J=docs/context/review/atlas5
D=${1:?CRUST1 sources}
Q=${2:?Physical experiment}
shift 2
if (($# == 0)); then echo 'Supply one or more certified root seeds' >&2; exit 2; fi
mkdir -p "$Q/cross"
for s; do
    case "$s" in
      1168653571) r="$J/evidence/controls/primary-first.json"; kind=repeat;;
      2027808484) r="$J/evidence/controls/primary-second.json"; kind=repeat;;
      1541067307|2027109451|1383485514|2221710166|2652135416|32621092|1374922973|1529702797)
        r="$Q/cert/$s.json"; kind=fresh; cmp "$r" "$J/evidence/inputs/$s.json";;
      *) echo 'Uncertified source. Do not silently substitute a control.' >&2; exit 2;;
    esac
    python "$J/reach5.py" "$Q" "$kind" "$r"
    python "$J/network5.py" "$D" "$Q" "$r"
    python "$J/sailing5.py" "$Q" "$kind" "$r"
    python "$J/witness5.py" "$Q" "$kind" "$r"
    python "$J/certify_links5.py" "$Q" "$kind" "$r" > "$Q/cross/$s.json"
    python "$J/local5.py" "$Q" "$r" > "$Q/cross/$s-local.json"
    python "$J/supply5.py" "$Q" "$r" "$Q/cross/$s.json"
    python "$J/verify_supply5.py" "$Q" "$s" > "$Q/cross/$s-owner.json"
done
