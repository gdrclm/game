"""Measure real read and serialization separately, including the first lazy source opens."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import resource
import sys
import time
from root_detail import Detail,W,H,S


def measure(d,x,y,size,records):
    x=max(0,min(W-size,x-size//2))
    y=max(0,min(H-size,y-size//2))
    start=time.perf_counter()
    a=d.region(x,y,size,size,step=d.n,records=records,history=True)
    made=time.perf_counter()
    raw=json.dumps(a,allow_nan=False,separators=(',',':'),sort_keys=True).encode()
    saved=time.perf_counter()
    return dict(x=x,y=y,width=size,profiles=records,parents=len(a['parents']),
        cells=len(a['cells']),references=len(a['references']),bytes=len(raw),
        checksum=sha256(raw).hexdigest()),[made-start,saved-made]


def survey(folder,pin):
    start=time.perf_counter()
    d=Detail(folder,pin)
    opened=time.perf_counter()-start
    # A measured landing, on the dry side. The selected address is held fixed across sizes.
    t=sorted(d.grid.ports)[0][0]
    _,x,y,_,_=d.grid.decode(t)
    rows=[]
    for records in (False,True):
        for size in (1,S,S*4,S*8,S*16):
            ref=None
            elapsed=[]
            for j in range(4):
                shape,seconds=measure(d,x,y,size,records)
                if ref is None:
                    ref=shape
                else:
                    assert ref==shape
                elapsed.append(seconds)
            rows.append(dict(**ref,seconds=elapsed))
    files=d.places['files']
    total=sum((folder/k).stat().st_size for k in files)
    data={name:(folder/name).stat().st_size for name in ('world.json.gz','view.json.gz','places.json')}
    return dict(root=d.prefix,pin=pin,seconds=opened,units=['read','encode'],location=t,
                physicalCount=len(files),physicalBytes=total,main=data,
                bytesWithSources=total+sum(data.values()),samples=rows,
                maxRSSKiB=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
                python=sys.version.split()[0])


if __name__=='__main__':
    args=argparse.ArgumentParser(description=__doc__)
    args.add_argument('out',type=Path)
    args.add_argument('--pin',required=True)
    opt=args.parse_args()
    print(json.dumps(survey(opt.out,opt.pin),indent=1,allow_nan=False))
