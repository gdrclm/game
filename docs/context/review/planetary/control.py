"""Reproduce L as an independent control. Never feed an M output into L."""
from pathlib import Path
import sys,time,json,resource
import numpy as np
from pin import setup,KM,PAIRS,digest
from vertical import lower_fraction
from cloud import Cloud,integrate


def replay(d,t,i):
    clock=time.monotonic()
    ref,g,cols,st,z,l,a=setup(d,i)
    w=PAIRS[i]['integrated']
    seed=w['seed']
    previous=Path(__file__).resolve().parent.parent/'vertical-exchange/evidence/wall'
    record=json.loads((previous/f'{seed}.json').read_bytes())
    b=lower_fraction(np.maximum(0,z)*KM,l,cols,a)
    state=Cloud.split(st,b[0])
    for y in range(3):
        p=np.zeros_like(z)
        for k,col in enumerate(cols):
            obs,_=integrate(state,g,col,b[k],ref['steps'],1000,fast=True)
            p+=obs['precip']
            old=record['trace'][4*y+k]
            assert digest(*list(vars(state).values())[:6])==old['end']
            assert state.cloud.max()==state.falling.max()==0
    assert digest(p)==record['rainHash']
    dest=t/'original'
    dest.mkdir(exist_ok=True)
    np.savez_compressed(dest/f'{seed}.npz',precip=p,snow=state.snow)
    print(seed,'original time',round(time.monotonic()-clock,3),'rssKiB',resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
          'peak',float(p.max()),flush=True)


if __name__=='__main__':
    for i in sys.argv[3:]:
        replay(Path(sys.argv[1]),Path(sys.argv[2]),int(i))
