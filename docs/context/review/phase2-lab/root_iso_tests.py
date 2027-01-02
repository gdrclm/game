"""Exercise the actual camera, inverse projection and chunk store against verified handoff addresses."""
from pathlib import Path
from tempfile import TemporaryDirectory
from hashlib import sha256
import json
import subprocess
import argparse
from root_detail import W,H,N,Detail


def bridge(d):
    g=d.grid
    raster=g.raster().tobytes()
    # Traverse all positions, retain data from both sides of folds, wet/dry
    # crossings, repeated parent support, routes, chart corners and chunk edges.
    where={(0,0),(0,H-1),(W-1,0),(W-1,H-1),(21,21),(20,21),(21,20),(1023,500),(1024,500)}
    for y in range(0,H,47):
        where.update(((0,y),(W-1,y)))
    for x in range(0,W,47):
        where.update(((x,0),(W-1-x,0),(x,H-1),(W-1-x,H-1)))
    for t in [a for pair in sorted(g.ports)[::167] for a in pair]+sorted(g.lines)[::79]:
        _,x,y,n,_=g.decode(t)
        where.add((x,y))
        where.add((x+n-1,y+n-1))
    rows=[]
    for j,(x,y) in enumerate(sorted(where)):
        step=(j*419)%(4*d.n)
        rec=d.place(g.token(x,y),step)
        rows.append((x,y,rec,d.parent(rec['parent'],step,(j*71)%1440,False)))
    meta=dict(version=d.places['version'],pin=d.pin,root=d.prefix,physical=N+63*len(g.ids),
              raster=sha256(raster).hexdigest(),fine=g.ids.tolist(),samples=rows)
    manifest=json.dumps(meta,allow_nan=False,separators=(',',':')).encode()
    with TemporaryDirectory()as w:
        grid=Path(w)/'grid.i32'
        grid.write_bytes(raster)
        result=json.loads(subprocess.check_output(['node',Path(__file__).with_name('root_iso.cjs'),
            grid,sha256(manifest).hexdigest()],input=manifest))
    assert result['pin']==d.pin and result['raster']==sha256(raster).hexdigest()
    return result


if __name__=='__main__':
    args=argparse.ArgumentParser(description=__doc__)
    args.add_argument('out',type=Path)
    args.add_argument('--pin',required=True)
    opt=args.parse_args()
    print(json.dumps(bridge(Detail(opt.out,opt.pin)),indent=1,allow_nan=False))
