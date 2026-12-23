#!/usr/bin/env bash
# From the repository root. No automatic world selection or production writes.
set -euo pipefail
export OPENBLAS_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1
unset L_VOLATILITY
F=docs/context/review/atlas4
E=$F/evidence
roots=(2027808484 1168653571 1541067307 2027109451)
blind=(1383485514 2221710166 2652135416 32621092)
all=("${roots[@]}" "${blind[@]}")
for f in "$F"/*.cjs; do node --check "$f"; done
python "$F/climate_controls.py" | cmp - "$E/climate-controls.json"
echo 'Verified local controls'
if (( $# == 0 )); then exit 0; fi
if (( $# != 4 )) || [[ $4 != full && $4 != verify ]]; then
    echo 'Usage: bash check.sh [D X Y full|verify]' >&2
    exit 2
fi
D=$1
X=$2
Y=$3
mode=$4
[[ -d $D && -d $X/joint && -d $Y ]]
python "$F/seeds.py" "$D" | cmp - "$E/sources.json"
if [[ $mode == full ]]; then
    for m in joint repeat raw old geometry climate noSnowExchange oneLevel half twoKm off assay control; do
        [[ ! -e $Y/$m ]] || { echo "Refusing to overwrite $Y/$m" >&2; exit 1; }
    done
    python "$F/check_crust.py" "$D" "$X" | cmp - "$E/crust.json"
    python "$F/check_identity.py" "$D" "$Y/joint" | cmp - "$E/identity.json"
    for m in joint repeat; do
        python "$F/simulation.py" "$D" "$Y" "$X" "$m" "${all[@]}" | tee "$Y/$m.log"
    done
    python "$F/simulation.py" "$D" "$Y" "$X" raw roots | tee "$Y/raw.log"
    for m in old geometry climate noSnowExchange oneLevel half twoKm off; do
        python "$F/simulation.py" "$D" "$Y" "$X" "$m" "${roots[0]}" | tee "$Y/$m.log"
    done
    python "$F/proof4.py" "$D" "$Y" "${all[@]}"
    python "$F/sills.py" "$Y" "${roots[@]}"
    python "$F/routes4.py" "$Y" "${roots[@]}"
    python "$F/survey4.py" "$D" "$Y" "${blind[@]}"
    python "$F/sensitivity4.py" "$D" "$Y" "${blind[@]}" | cmp - "$E/holdout/sensitivity.json"
    node "$F/headless.cjs" "$Y/control"
    python "$F/assay4.py" "$Y" combined "${all[@]}"
fi
# Re-open the physical outputs. Keep historical statistical controls independent.
cmp "$Y/control/runtime.json" "$E/runtime.json"
python "$F/roundoff.py" "$Y/raw" "$Y/joint" | cmp - "$E/heat.json"
python "$F/contrast4.py" "$Y" "$X" "${roots[@]}" | cmp - "$E/physical.json"
python "$F/contrast4.py" "$Y" "$X" "${blind[@]}" | cmp - "$E/holdout/h4-final.json"
python "$F/contrast4.py" "$Y" "$X" cross | cmp - "$E/cross.json"
python "$F/phaseclock.py" "$Y" 1168653571 2027808484 | cmp - "$E/phaseclock.json"
echo 'Verified physical data, common surfaces, interventions and seasonal snapshots'
python "$F/check_routes.py" "$Y" "${roots[@]}" | cmp - "$E/routes-verified.json"
python "$F/extent4.py" "$Y" "${all[@]}" | cmp - "$E/extent.json"
python "$F/handoff4.py" "$Y" "${roots[@]}" | cmp - "$E/handoff.json"
python "$F/handoff4.py" "$Y" "${blind[@]}" | cmp - "$E/holdout/handoff_holdout.json"
python "$F/regional4.py" "$Y" "${roots[@]}" | cmp - "$E/regional-native.json"
python "$F/regional4.py" "$Y" "${roots[@]}" --local | cmp - "$E/regional-all.json"
python "$F/regional4.py" "$Y" "${blind[@]}" --local | cmp - "$E/holdout/regional_holdout.json"
python "$F/patches4.py" "$Y" "$E/regional-all.json" | cmp - "$E/windows.json"
python "$F/patches4.py" "$Y" "$E/holdout/regional_holdout.json" | cmp - "$E/holdout/windows_holdout.json"
echo 'Verified physical reachability, coordinate handoff and local surfaces'
node "$F/contract4.cjs" "$Y" "${all[@]}" | cmp - "$E/owners/contracts-final.json"
python "$F/verify4.py" "$Y" | cmp - "$E/verified.json"
echo 'Atlas-4 evidence reproduced. Eight strict experimental refusals are retained.'
