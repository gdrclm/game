"""Measure and persist shortest paths for later consumers. No recomputation of the climate."""
from pathlib import Path
import sys
import json
from shore_source import measured
from shores import grids,clusters,compare,overlaps
from sphere import Planet


def run(p,q,out,s):
    t,bank,b,i,m=measured(p,q,s)
    local,macro=grids(p,t)
    mainland=set(a['anchorCell'] for a in b['continents'])
    rows=local.distance(mainland)
    groups=clusters(rows,mainland)
    alt=macro.distance(mainland)
    full=local.distance(mainland,endpoint=1.)
    intersections=overlaps(groups,b)
    o=dict(seed=s,origin=i,rows=rows,groups=groups,alt=alt,full=full,intersections=intersections)
    print(s,len(rows),len(groups),len(clusters(rows,mainland,mutual=True)),compare(rows,alt),compare(rows,full),flush=True)
    (out/f'{s}-shore.json').write_text(json.dumps(o,separators=(',',':'),allow_nan=False))


if __name__=='__main__':
    p=Planet()
    q,out=map(Path,sys.argv[1:3])
    out.mkdir(exist_ok=True,parents=True)
    for s in map(int,sys.argv[3:]):
        run(p,q,out,s)
