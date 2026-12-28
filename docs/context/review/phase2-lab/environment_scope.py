"""Bind real seasonal exposure of a terrestrial consumer to the current clock and exact cell sets."""
from pathlib import Path
import numpy as np
from hashlib import sha256
import sys
import json
from physical_access import E,states,bind,read_access,Planet,fingerprint,content,read,unpack
import intersection
import exposure


def run(p,out,row,a,receipt):
    m,x,obs,_,f,_,_=bind(p,out,row)
    cert=receipt['certificate']
    assert cert['origin']==row['origin']==fingerprint(m)==receipt['origin']
    assert cert['access']==fingerprint(a)
    s=m['seed']
    d=out/m['mode']/'bound'
    b=read_access(out,row,a)
    coord=unpack(d/f'{s}-grid.npz')
    assert content(coord)==receipt['coordinates']
    assert sha256((d/f'{s}-environment.json').read_bytes()).hexdigest()==receipt['input']
    assert np.array_equal(coord['body']>=0,x['z']>0)
    pairs=intersection.from_source(p,d,receipt,m,x,obs,f['tick'],coord)
    area=exposure.from_source(p,d,pairs,cert,m,x,obs,f['tick'],coord,b)
    return dict(seed=s,origin=row['origin'],mode=m['mode'],pairs=pairs,dry=area)


if __name__=='__main__':
    out=Path(sys.argv[1])
    p=Planet()
    cases=states()
    seals=read(E/'access-2.json')['observed']
    receipts=read(E/'environments.json')
    print(json.dumps([run(p,out,*args) for args in zip(cases,seals,receipts,strict=True)],indent=1,allow_nan=False))
