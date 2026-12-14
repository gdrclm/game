#!/usr/bin/env bash
set -euo pipefail
D=${1:?working directory}
mkdir -p "$D"
for f in crust1.0.tar.gz crust1.0-addon.tar.gz; do
    curl -fsSL "https://igppweb.ucsd.edu/~gabi/crust1/$f" -o "$D/$f"
done
v=6cdcbf021178e9adf65e7f9c3d77c5497a976bf4
for f in {global_gprv,cratons,oc_boundaries}.{shp,shx,prj,dbf}; do
    curl -fsSL "https://raw.githubusercontent.com/dhasterok/global_tectonics/$v/plates%26provinces/shp/$f" -o "$D/$f"
done
