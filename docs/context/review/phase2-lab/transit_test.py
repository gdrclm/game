"""Pre-integration tests. Exact four paths versus sparse remap, air and water budgets."""
from pathlib import Path
import sys
import json
import numpy as np
from simulation import inputs,SHAPE,Planet
from sphere import Flow,N
from ground import read_solid
from layer_flow import HIGH,LOW,LayerFlow
from slope_parcel import Ascent,reach,work
from transit import Transit,build,forcing
from pin import digest
from thermo import DAY
from proof4 import fingerprint


def analytic():
    # 200 m critical height, log saturation threshold at 100 m, then half the frequency.
    unit=np.ones(6)
    d=.01**2*unit
    w=.005**2*unit
    z=1000.*unit
    l=np.array([0.,100.,200.,500.,1000.,0.])
    e=np.r_[4.*unit[:5],0.]
    h=reach(d,w,z,e,l)
    assert np.allclose(h,[400.,100.+3./(.01+np.sqrt(.01**2+3.*w[1])),200.,200.,200.,0.])
    assert np.allclose(work(d,w,h,l),e)
    assert np.all(reach(d*0,w*0,z,e,l)[:5]==z[:5])
    for args in [(-d,w,z,e,l),(d,-w,z,e,l),(d,w,-z,e,l),(d,w,z,-e,l),(d,w,z,e,-l)]:
        try:
            reach(*args)
        except ValueError:
            continue
        raise AssertionError('bad work input accepted')


def error(x,w):
    y=np.abs(x)
    return dict(mean=float(np.mean(y)),weighted=float(y@w/w.sum()),max=float(np.max(y)),
                q99=float(np.quantile(y,.99)))


def sensitivity(driver,phase):
    f=driver.flow
    m=f.lift
    a,b,t,cols=m.solve(phase,2)
    h0,h1=cols['dry'][0],cols['moist'][0]
    pars=m.parameter(phase,2)
    refined=m.parameter(phase,4)
    interp=m.interpolated(phase)
    w=f.stream
    rho=np.linspace(0.,1.,len(w))
    # Do not choose a favourable humidity or season. Measure LCL and transmitting mass separately.
    stats=[]
    for label,q in [('dry',rho*0),('ramp',rho),('near',.9+.1*rho),('full',np.ones(len(w)))]:
        share,h,sat=m.apply(pars,q)
        precise,hh,ll=m.apply(pars,q,exact=t)
        intr,ih,_=m.apply(interp,q)
        high,dh,_=m.apply(refined,q)
        assert np.all((share>=m.lowest-1.e-14)&(share<=LOW))
        expected=np.minimum(work(a,b,m.depth,sat),m.energy)
        # When the parcel stops dry, its continuation above the LCL is irrelevant.
        assert np.allclose(work(a,b,h,sat),expected,rtol=1.e-10,atol=1.e-10)
        before=None
        if label in ('dry','full'):
            orig=h0 if label=='dry' else h1
            base=m.layer(orig)
            before=dict(height=error(h-orig,w),share=error(share-base,w),
                        differentAccess=int(np.sum((base==0)!=(share==0))))
        stats.append(dict(kind=label,lcl=error(sat-ll,w),toExact=error(share-precise,w),
                          hToExact=error(h-hh,w),toCache=error(intr-share,w),toFine=error(high-share,w),
                          piecewise=before,lowerFraction=float(share@w/w.sum()),height=float(h@w/w.sum())))
    return dict(phase=phase,rows=stats)


def paired(f,dt,pars):
    rng=np.random.default_rng(76332)
    count=0
    worst=0.
    single=0.
    balance=0.
    dry=0.
    change=[]
    for q in [rng.uniform(size=len(f.up)),np.ones_like(f.src),np.zeros_like(f.src)]:
        share,h,sat=f.lift.apply(pars,q)
        change.append(share)
        for low,high in [(f.alo,f.ahi),(rng.uniform(0.,10.,size=N),rng.uniform(0.,25.,size=N)),
                         (np.zeros(N),rng.uniform(0.,100.,N)),(rng.uniform(0.,25.,N),np.zeros(N)),
                         ((rng.random(N)<.002)*1.,(rng.random(N)<.002)*1.)]:
            u,v=f.remap(low,high,share,dt)
            a,b=f.direct(low,high,share,dt)
            diff=max(abs(u-a).max(),abs(v-b).max())
            err=abs((u.sum()+v.sum())-(low.sum()+high.sum()))/(low.sum()+high.sum())
            if low is f.alo:
                dry=max(dry,max(abs(u/low-1.).max(),abs(v/high-1.).max()))
            else:
                single=max(single,diff)
            worst=max(worst,diff)
            balance=max(balance,err)
            assert u.min()>=0 and v.min()>=0 and np.allclose(u,a,atol=1.e-10,rtol=1.e-12)
            assert np.allclose(v,b,atol=1.e-10,rtol=1.e-12) and err<1.e-13
            count+=1
    assert np.array_equal(f.lift.apply(pars,q)[0],share) and dry<1.e-12
    negatives=0
    for func in [lambda:f.remap(low,high,share,dt*2),lambda:f.remap(low,high,share-1.,dt),
                 lambda:f.remap(low,high,share+1.,dt),lambda:f.lift.apply(pars,q+2.),
                 lambda:f.lift.apply(pars,q*np.nan),lambda:f.lift.interpolated(1.1)]:
        try:
            func()
        except ValueError:
            negatives+=1
        else:
            raise AssertionError('should reject')
    return dict(pathTests=count,negative=negatives,uniform=float(dry),direct=float(worst),
                directTracer=float(single),mass=float(balance),wetDry=int(np.sum(change[1]!=change[2])))


def setup(p,folder,s):
    m,x=read_solid(folder,s)
    inp=inputs(s)
    assert inp['W']==m['W'] and inp['streams']==m['streams']
    z=x['z'].reshape(SHAPE)
    driver=Transit(p,z,inp['wind'],parcel=Ascent)
    return m,inp,z,driver


def test(p,folder,s):
    m,inp,z,d=setup(p,folder,s)
    f=d.flow
    assert d.stats['massResidual']<1.e-11 and d.stats['maxCFL']<=HIGH
    wind=forcing(p,inp['wind'],d.stats)
    inverse,err,q=build(p,d,-wind,parcel=Ascent)
    assert digest(-q)==d.stats['flux']
    result=paired(f,d.dt,f.lift.interpolated(0.))
    rev=paired(inverse,d.dt,inverse.lift.parameter(0.,2))
    assert np.array_equal(inverse.up,np.flatnonzero(f.slopes[4]))
    flat=np.zeros_like(z)
    level=Transit(p,flat,inp['wind'],parcel=Ascent)
    g=level.flow
    assert g.lift is None and not len(g.up)
    x,y=[np.linspace(k,2+k,N) for k in (0.,8.)]
    a,b=g.remap(x,y,np.zeros(0),level.dt)
    delta=max(abs(u-g.advance(v,level.dt)[0]).max() for u,v in [(a,x),(b,y)])
    assert delta<1.e-12
    assert not np.array_equal(f.up,inverse.up)
    return dict(seed=s,surface=fingerprint(m),flow=d.stats,steps=d.n,positive=result,
                reverse=rev,flat=float(delta),sensitivity=[sensitivity(d,phase) for phase in
                (0.,.0625,.3125,.5625,.8125,1.)])


if __name__=='__main__':
    analytic()
    p=Planet()
    print(json.dumps([test(p,Path(sys.argv[1]),int(s)) for s in sys.argv[2:]],indent=1))
