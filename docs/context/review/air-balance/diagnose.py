"""Recheck the original uniform probe and identify the remaining peak locations."""
from pathlib import Path
import numpy as np
import sys,json
from carrier import HERE,project,DAY
from thermo import air
from worlds import PAIRS,SHAPE,DX,KM,model


def investigate(d,t,i):
    info,g,cols,st,z,fields=model(d/'causal-slip',i)
    seed=info['seed']
    arr=np.load(t/'wall'/f'{seed}.npz')
    p,a=arr['precip'],arr['A']
    w=fields['prevailingWindField']
    u,v=[np.asarray(w[k+'Values']).reshape(SHAPE) for k in ('x','y')]
    speed=cols[0].speed/np.hypot(u,v)
    f,meta=project(a,speed*u,speed*v,DX)
    row=json.loads((t/'wall'/f'{seed}.json').read_bytes())
    assert meta==row['meta']
    one=np.ones_like(z)
    flat,_=project(one,speed*u,speed*v,DX)
    dt=min(DAY/4,flat.limit)
    def excess(flow,step):
        return float(air(flow,step,one,one,one*0,one*0)[2].sum())
    raw=excess(g.flow,DAY/4)
    baseline=json.loads((HERE.parent/'water-cycle/evidence/convergence.json').read_bytes())[i]
    assert raw==baseline['fixedCapacityExcess']
    fixed=excess(flat,dt)
    assert fixed/one.size<1e-10
    k=np.unravel_index(p.argmax(),SHAPE)
    peak=slice(max(0,k[0]-1),k[0]+2),slice(max(0,k[1]-1),k[1]+2)
    highest=np.maximum(z,0)*KM
    # height at most concentrated cells, without choosing a target threshold
    top=np.argsort(p.ravel())[-328:]
    return dict(seed=seed,dt=dt,raw=raw,rawSameStep=excess(g.flow,dt),projected=fixed,
        relativeCorrection=meta['correction']/meta['rawNorm'],
        donorSpeed50_99_max=np.percentile(np.maximum.reduce(f.speed),[50,99,100]).tolist(),
        peakHeightKm=float(highest[k]),neighborhoodKm=highest[peak].tolist(),
        top328AltitudeMedianKm=float(np.median(highest.ravel()[top])),
        top328Water=int((z.ravel()[top]<=0).sum()),
        peakSnow=float(arr['snow'][k]),snowMax=float(arr['snow'].max()),
        maxSeasonMassError=max(abs(h['residual']) for h in row['history']),
        maxVaporError=max(abs(h['vaporError']) for h in row['history']))


if __name__=='__main__':
    d,t=map(Path,sys.argv[1:])
    print(json.dumps([investigate(d,t,i) for i in range(len(PAIRS))],indent=1))
