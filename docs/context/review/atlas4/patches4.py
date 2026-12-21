"""Stitch local windows by source tokens. Retain the physical double faces at chart corners."""
import sys
import json
import subprocess
from pathlib import Path
import numpy as np
from settings import HERE
from proof4 import Planet, read, load, fingerprint
from tiles import surface
from sampling4 import Sampling, adjacent


def stitch(p,s,t,anchor,manifest,expected):
    parents=np.flatnonzero(t.body==anchor)
    cells=parents[:,None]*64+np.arange(64)
    nb=adjacent(p,cells.ravel()).reshape(len(parents),64,4)
    contour=np.arange(64).reshape(8,8)
    borders=(contour[:,-1],contour[:,0],contour[-1,:],contour[0,:])
    ghost=np.hstack([nb[:,row,k] for k,row in enumerate(borders)])
    # Verify all 32 ordered faces, including mutual directions at chart ends.
    steps=adjacent(p,ghost.ravel()).reshape(len(parents),4,8,4)
    for k,row in enumerate(borders):
        inverse=np.full((len(parents),8),k^1)
        if k>=2:
            fold=parents//256==(127 if k==2 else 0)
            inverse[fold]=k
        assert np.array_equal(np.take_along_axis(steps[:,k],inverse[:,:,None],axis=-1)[:,:,0],cells[:,row])
    signed=s.get(ghost)
    rows=[dict(key=int(k),heights=v.tolist(),halo=list(zip(a.tolist(),b.tolist(),strict=True)))
          for k,v,a,b in zip(parents,s.get(cells),ghost,signed,strict=True)]
    payload=dict(windows=rows,manifest=manifest,expected=expected)
    result=json.loads(subprocess.check_output(['node',HERE/'patches4.cjs'],
          input=json.dumps(payload,allow_nan=False,separators=(',',':')).encode()))
    assert result['manifest']==manifest
    return result


def inspect(p,y,report):
    seed=report['seed']
    m,x,o=load(p,y,seed,pinned=report['origin'])
    t=surface(p,x,o)
    s=Sampling(p,x,t)
    rows={}
    for k,record in report['curvature'].items():
        cells=(np.flatnonzero(t.body==int(k))[:,None]*64+np.arange(64)).ravel()
        assert s.footprint(cells)==record
        rows[k]=stitch(p,s,t,int(k),fingerprint(m),record)
    assert len(rows)+report['certified']['checked']==report['retained']
    return dict(seed=seed,pieces=rows,detailedSurface=report['mixedElevation'])


if __name__=='__main__':
    p=Planet()
    print(json.dumps([inspect(p,Path(sys.argv[1]),r) for r in read(Path(sys.argv[2]))],
                     indent=1,allow_nan=False))
