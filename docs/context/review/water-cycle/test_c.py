import json
import numpy as np
from transport import Flow,digest
from thermo import Column,air,saturation,ZERO


def profile(z,lat=1.,season=.5):
    return Column(z,np.full_like(z,lat),np.full_like(z,season),np.full_like(z,5.))


def sweep(reverse=False,ridge=True,cold=False):
    z=np.zeros((1,21))
    z[0,10]=3 if ridge else 0
    col=profile(z,0. if cold else 1.,0.)
    speed=-5 if reverse else 5
    flow=Flow.centered(z*0+speed,z*0,5000)
    q=z*0
    q[0,18 if reverse else 2]=.9*profile(z*0).capacity[0,0]
    stock=q.sum()
    p=z*0
    for _ in range(16):
        q,e,r,lost=air(flow,1000,q,col.capacity,z*0,col.fraction(1000))
        p+=r
        assert lost==0 and not e.any() and np.all(q>=0) and np.all(r>=0)
        assert abs(stock-q.sum()-p.sum())<1e-10
    return q,p


def evaporation(n,initial=1000.):
    z=np.zeros((1,2))
    col=profile(z)
    f=Flow.centered(z,z,5000)
    liquid=z+initial
    q=z
    for _ in range(n):
        q,e,r,l=air(f,3600/n,q,col.capacity,liquid,col.fraction(3600/n))
        liquid-=e
        assert np.all(liquid>=0) and not r.any() and l==0
        assert np.max(abs(liquid+q-initial))<1e-10
    return float(q[0,0])


def convergence(n):
    # Constant flow for 40 km. Exact parcel exits with min(initial, summit capacity).
    dx=1000/n
    x=np.arange(100*n)*dx
    z=np.maximum(0,3-abs(x-40000)/3000)[None,:]
    col=profile(z)
    f=Flow.centered(z*0+5,z*0,dx)
    initial=profile(z*0).capacity[0,0]
    def bell(a):
        return initial*.95*np.exp(-((a-20000)/6000)**2)
    q=bell(x)[None,:]
    rain=z*0
    for _ in range(80*n):
        q,_,p,_=air(f,dx/10,q,col.capacity,z*0,z*0)
        rain+=p
    assert abs(q.sum()+rain.sum()-bell(x).sum())<1e-9
    # Compare in the interior, away from tails and boundary conditions.
    mask=(x>=48000)&(x<=72000)
    exact=np.minimum(bell(x-40000),col.capacity.min())
    return float(abs(q[0,mask]-exact[mask]).mean())


if __name__=='__main__':
    assert 610<saturation(ZERO)<612
    warm,_=sweep(ridge=False)
    cold,snow=sweep(ridge=False,cold=True)
    lee,r=sweep()
    flip,back=sweep(True)
    assert 0<cold.sum()<warm.sum() and snow.sum()>0
    assert 0<lee.sum()<warm.sum() and r[0,10]>0
    assert np.array_equal(flip[:,::-1],lee) and np.array_equal(back[:,::-1],r)
    assert np.array_equal(sweep()[0],lee)
    evap=[evaporation(n) for n in (1,2,4,8)]
    assert np.ptp(evap)<1e-12 and 0<evap[0]<1000
    assert evaporation(1,0)==0 and evaporation(1,.01)==.01
    errors=[convergence(n) for n in (1,2,4)]
    assert errors[0]>errors[1]>errors[2]
    print(json.dumps(dict(warm=warm.sum(),cold=cold.sum(),lee=lee.sum(),ridgeRain=r.sum(),
        evaporation=evap,convergence=errors,hash=digest(warm,cold,lee,r)),indent=2))
