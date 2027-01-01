"""Read the same clock at the actual intersection, not the entire catchment."""
from pathlib import Path
import numpy as np
from hashlib import sha256
import sys
import json
from roots import ALL,snapshot,read
from water_support import read_geometry
from sphere import Planet,N

E=Path(__file__).parent/'evidence'


def unique_cell(data,offset):
    return np.bincount(offset,data)


def measure(p,q,out,s):
    from roots import CONFIRMED
    m,x,obs,w,clock=snapshot(p,q,s,tick=True)
    inputs,coord=read_geometry(q,s)
    ref=next(r for r in read(E/'water-physical.json') if r['seed']==s)
    assert ref['origin']==CONFIRMED[s]['origin']
    return from_source(p,out,ref,m,x,obs,clock,coord)


def from_source(p,out,ref,m,x,obs,clock,coord):
    s=m['seed']
    assert ref['seed']==s
    previous=(out/f'{s}-water.json').read_bytes()
    assert json.loads(previous)['physical']==ref['origin']
    assert sha256(previous).hexdigest()==ref['support']
    earlier={int(r['id'].removeprefix('drain_')):r for r in json.loads(previous)['rows']}
    idx=np.flatnonzero(x['z']>0)
    # Spatially exact set. Sorting by band and then basin is independent of incidental input order.
    tags=np.column_stack([coord[k][idx] for k in ('climate','drainage')])
    pairs,group,count=np.unique(tags,axis=0,return_inverse=True,return_counts=True)
    group=group.ravel()
    assert (pairs[group]==tags).all() and np.all(pairs>=0)
    outflux={}
    n=m['steps']
    for k in range(4):
        # Use the packed chronology and its actual closure/recharge bands.
        def flag(j):
            return np.unpackbits(clock[k*n:(k+1)*n,j],axis=1,bitorder='little').astype(bool)
        dry=~flag(1)[:,idx]
        bank=flag(3)
        new=flag(5)[:,idx]
        shore=np.zeros_like(dry)
        for neighbor in p.neighbors[idx].T:
            shore|=bank[:,neighbor]
        withSource=(shore|new)&dry
        D,E1,rain,thaw=[obs[key][8+k,idx] for key in ('airDeficit','evap','rain','melt')]
        first=D>0
        second=first&~obs['inundated'][8+k,idx].astype(bool)
        lack=np.maximum(0.,D-(rain+thaw))
        unmet=np.divide(D-E1,D,out=np.zeros_like(D),where=first)
        drought=np.divide(lack,D,out=np.zeros_like(D),where=second)
        def record(key,quantity):
            value=unique_cell(quantity,group)
            outflux.setdefault(key,[]).append(value)
        record('unmet',unmet)
        record('drought',drought)
        record('dry',dry.sum(0))
        record('locallyBacked',withSource.sum(0))
        record('positive',first)
        record('exposed',second)
    anchors,which=np.unique(pairs[:,1],return_inverse=True)
    for name,v in outflux.items():
        check=np.stack([earlier[key][name] for key in anchors])
        sums=np.array([np.bincount(which,z) for z in v]).T
        if not np.allclose(check,sums,atol=1.e-12,rtol=3.e-14):
            raise ValueError('area lost '+name)
    rows=[]
    for j,(b,d) in enumerate(pairs):
        rows.append(dict(band=f'band_{b}',basin=f'drain_{d}',cells=int(count[j]),
                    **{k:[float(u[j]) for u in vals] for k,vals in outflux.items()}))
    blob=json.dumps(dict(seed=s,origin=ref['origin'],support=ref['support'],
                    steps=n,records=rows),separators=(',',':'),allow_nan=False).encode()
    (out/f'{s}-intersections.json').write_bytes(blob)
    cross=np.bincount(which)>1
    print(s,len(rows),cross.sum(),file=sys.stderr,flush=True)
    return dict(seed=s,sha=sha256(blob).hexdigest(),origin=ref['origin'],support=ref['support'],
                pairs=len(rows),land=int(count.sum()),crossingBasins=int(cross.sum()),
                multiCells=int(count[cross[which]].sum()))


if __name__=='__main__':
    q,out=map(Path,sys.argv[1:3])
    cases=tuple(map(int,sys.argv[3:])) or ALL
    p=Planet()
    print(json.dumps([measure(p,q,out,s) for s in cases],indent=1,allow_nan=False))
