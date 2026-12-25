"""Integral work, re-entry and interpolation of stratification. Both moisture endpoints."""
import sys
import json
from pathlib import Path
import numpy as np
from ground import read_solid
from simulation import inputs,SHAPE,Planet
from transit import Transit
from transit_test import error,paired
from slope_work import exact,integral
from barrier_air import invert
from slope_parcel import reach
from proof4 import fingerprint


def fixtures():
    z=np.tile(np.array([0.,100.,200.,500.,1000.]),(101,1))
    e=np.full(len(z),4.)
    l=np.linspace(0.,1000.,len(z))
    for dry,wet in [(.0001,.000025),(.000025,.0001),(.0001,.0),(0.,.0001),(0.,0.)]:
        d=np.full((len(z),4),dry)
        m=np.full_like(d,wet)
        h,r=exact(z,d,m,e,l)
        expected=reach(d[:,0],m[:,0],z[:,-1],e,l)
        assert np.allclose(h,expected,rtol=0.,atol=1.e-10) and not r.any()
    dry=np.array([[.0004,0.,0.,0.]])
    wet=np.zeros_like(dry)
    h,r=exact(z[:1],dry,wet,np.array([1.]),np.array([100.]))
    assert h[0]==50. and r[0]==1.


def test(p,folder,s):
    m,x=read_solid(folder,s)
    d=Transit(p,x['z'].reshape(SHAPE),inputs(s)['wind'],r=2,segments=16)
    f=d.flow
    a=f.lift
    w=f.stream
    check=paired(f,d.dt,a.cache[0])
    rows=[]
    for phase in (0.,.03125,.28125,.53125,.78125,1.):
        z,v,t,cap=a.layers(phase,a.resolution)
        assert np.array_equal(a.z,z)
        n=z.shape[1]-1
        dry,wet=v[:,:n].copy(),v[:,n:-1].copy()
        other,refined,_,_=a.layers(phase,4)
        l=other.shape[1]-1
        d2,m2=refined[:,:l].copy(),refined[:,l:-1].copy()
        x=np.linspace(0.,1.,len(w))
        for kind,rh in [('dry',x*0),('ramp',x),('near',.9+.1*x),('full',np.ones_like(x))]:
            before=a.reentry
            share,h,sat=a.apply(v,rh)
            reentries=a.reentry-before
            dif=np.maximum(h-sat,0.)
            used=integral(z,dry,h)-integral(z,dry,dif)+integral(z,wet,dif)
            stop=h<a.depth
            residual=np.maximum(0.,used-a.energy)
            residual[stop]=abs(used-a.energy)[stop]
            assert residual.max()<1.e-8
            if kind in ('dry','full'):
                ref=invert((dry if kind=='dry' else wet).T,z.T,a.speed)[0]
                assert np.allclose(h,ref,rtol=1.e-10,atol=1.e-8) and not reentries
            exact_sat=a.exact_lcl(t,cap,rh)
            exact_sat=np.where(exact_sat>=cap,a.depth,exact_sat)
            bound,bh,_=a.apply(v,rh,exact_lcl=exact_sat)
            cached,ch,_=a.apply(a.interpolated(phase),rh)
            fine_sat=np.minimum(a.depth,-np.log(np.clip(rh,np.finfo(float).tiny,1.))*refined[:,-1])
            h2,_=exact(other,d2,m2,a.energy,fine_sat)
            fine=a.layer(h2)
            stat=dict(phase=phase,kind=kind,residual=float(residual.max()),reentry=reentries,
                      direct=error(bound-share,w),cache=error(cached-share,w),fine=error(fine-share,w),
                      lowerFraction=float(share@w/w.sum()))
            rows.append(stat)
    return dict(seed=s,surface=fingerprint(m),flow=d.stats,steps=d.n,positive=check,tests=rows)


if __name__=='__main__':
    fixtures()
    p=Planet()
    print(json.dumps([test(p,Path(sys.argv[1]),int(s)) for s in sys.argv[2:]],indent=1))
