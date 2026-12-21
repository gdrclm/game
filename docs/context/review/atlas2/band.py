"""Prescribed vapor-only controls. Compare all meshes in the same 64 bins."""
import json
import numpy as np
from pin import DX,columns
from vertical import lower_fraction,Exchange
from carrier import project
from weather import transfer


def run(r,shape,mirror=False):
    height=np.zeros((1,64*r))
    if shape=='ridge':
        height[:,24*r:28*r]=3
    thermal=np.ones_like(height)
    if shape=='cool':
        thermal[:,24*r:28*r]=1-(45/90)**1.18
    fraction=np.zeros_like(height)
    fraction[:,10*r:18*r]=.9
    if mirror:
        height,thermal,fraction=[x[:,::-1] for x in (height,thermal,fraction)]
    a,c=columns(height,thermal,0*height)
    b=lower_fraction(height,thermal,c,a)[0]
    col=c[0]
    speed=4*a.min()/a*(-1 if mirror else 1)
    f,_=project(a,speed,height*0,DX/r,True)
    dt=DX/32
    assert dt<=f.limit
    exchange=Exchange(col.capacity,b,dt,1000.)
    kernel=transfer(dt,col.t)
    v=col.capacity*fraction
    lo,hi=v*b,v*(1-b)
    cloud,fall,rain,zero=[np.zeros_like(v) for _ in range(4)]
    for _ in range(320):
        lo,hi,taken,j=exchange.advance(f,lo,hi,zero)
        cloud,fall,p,_=kernel.advance(f,cloud,fall,j)
        rain+=p
        assert not taken.any() and min(x.min() for x in (lo,hi,cloud,fall,p))>=0
    error=abs((lo+hi+cloud+fall+rain).sum()/v.sum()-1)
    assert error<1e-9
    if mirror:
        rain=rain[:,::-1]
    avg=rain.reshape(64,r).mean(1)
    return dict(shape=shape,refinement=r,dt=dt,cfl=dt/f.limit,relativeError=error,
        source=float(v.sum()/r),peakNative=float(rain.max()),peakCommon=float(avg.max()),
        capacityRange=float(np.ptp(col.capacity)),deposit=float(avg.sum()),bins=avg.tolist())


def measure():
    rows=[]
    for shape in ('flat','cool','ridge'):
        for r in (1,2,4):
            a=run(r,shape)
            b=run(r,shape,True)
            assert np.allclose(a['bins'],b['bins'],rtol=1e-10,atol=1e-10)
            assert np.isclose(a['source'],rows[0]['source'] if rows else a['source'])
            assert (a['deposit']<1e-9)==(shape=='flat')
            rows.append(a)
    return rows


if __name__=='__main__':
    print(json.dumps(measure(),allow_nan=False,indent=1))
