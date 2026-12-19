"""Measure geometry and face transport separately. Never join gameplay vertices."""
from pathlib import Path
import numpy as np
import sys,json
from pin import setup,DX,PAIRS
from worlds import N,EARTH


def inspect(d,i):
    ref,g,cols,s,z,l,a=setup(d,i)
    seam,h,*_=setup(d,i,True)
    seed=ref['info']['seed']
    root=d/'causal-slip'
    x=json.loads((root/'j'/f'{seed}-capture.json').read_bytes())
    grid=x['regionalGrid']
    w,k=grid['width'],grid['subdivision']
    ar=np.fromfile(root/'i'/f'{seed}.bin','<f8').reshape(-1,5)[:,0]
    assert ar.sum()==N and k==8
    assert x['g']['worldBounds']==dict(width=256,height=128)
    def xy(n):
        if n<N:
            return n%256,n//256
        j=n-N
        return grid['originX']+j%w/k,grid['originY']+j//w/k
    steps=small=0
    for route in x['g']['marineRouteGeometry']:
        for leg in route['legs']:
            path=list(map(xy,leg['vertices']))
            lengths=[abs(u-y)+abs(v-z) for (u,v),(y,z) in zip(path,path[1:])]
            assert set(lengths)<={1,1/k} and sum(lengths)==leg['travelMacroCells']
            steps+=len(lengths)
            small+=lengths.count(1/k)
    # East and west inward normals have opposite orientation. The same
    # positive face donor is seen once as departure and once as arrival.
    flows=[]
    for f in (g.flow,h.flow):
        assert not f.speed[2][-1].any() and not f.speed[3][0].any()
        through=a[:,-1]*f.speed[0][:,-1]-a[:,0]*f.speed[1][:,0]
        if not f.periodic:assert not through.any()
        dt=ref['dt']
        q=a*0
        q[:,[0,-1]]=a[:,[0,-1]]
        result,loss=f.advance(q,dt)
        assert not loss and abs(result.sum()-q.sum())<q.sum()*1e-12
        flows.append(dict(net=float(through.sum()*DX),gross=float(abs(through).sum()*DX),
            northSouth=0,relativeBudget=float((result.sum()-q.sum())/q.sum())))
    ratio=(np.pi*EARTH['radiusKm']*1000/128)/DX
    return dict(seed=seed,regional=grid,equalAreaKm2=(DX/1000)**2,geographicNorthSouthOverDX=ratio,
        geographicPolarEastWestOverDX=float(ratio*np.sin(np.pi/256)),
        areaInCells=float(ar.sum()),crossSeamDrainage=int((abs(g.donor%256-g.receiver%256)>1).sum()),drainageEdges=len(g.donor),
        marineSteps=steps,fineSteps=small,shoreMismatch=int(((z[:,0]>0)!=(z[:,-1]>0)).sum()),
        edgeTemperatureJumpK=float(abs(cols[0].t[:,0]-cols[0].t[:,-1]).max()),
        wallAndCylinderKgPerSec=flows)


if __name__=='__main__':
    print(json.dumps([inspect(Path(sys.argv[1]),i) for i in range(len(PAIRS))],indent=1))
