"""Independent top-down integration and four transfers on the same initial conditions."""
from pathlib import Path
import numpy as np
import sys
import json
from ground import read_solid
from simulation import inputs,SHAPE,Planet
from condensable import Limited,ProfileFlow,LOW,HIGH,N
from profile_capacity import Profile,tests
from proof4 import fingerprint,read

E=Path(__file__).parent/'evidence'


def direct(f,dt,profile,h,x,y):
    low=x.ravel()
    high=y.ravel()
    i,j,rate,up,down=f.slopes
    mass=f.mass[i]
    a=mass.copy()
    a[up]=np.minimum(f.lift.above(h),mass[up])
    hh,hl,lh,ll=profile.portions(i,a,f.received)
    flow=rate*dt
    def to(id,q):
        return np.bincount(id,q,minlength=N)
    def mapped(q,k):
        return flow*(q/a)*k[i]
    r=low/profile.low
    u=high/profile.high
    ll,hl,lh,hh=mapped(ll,r),mapped(hl,u),mapped(lh,r),mapped(hh,u)
    a0=low-to(i,ll+lh)+to(j,ll+hl)
    b0=high-to(i,hl+hh)+to(j,lh+hh)
    ld=np.maximum(0.,a-f.ahi[i])/a
    dr=to(j,f.received*flow)-to(i,ld*flow)
    moved=np.where(dr>=0,dr*a0/(f.alo+dr),dr*b0/(f.ahi-dr))
    return (a0-moved).reshape(x.shape),(b0+moved).reshape(y.shape)


def run(p,folder,s):
    m,x=read_solid(folder,s)
    d=Limited(p,x['z'].reshape(SHAPE),inputs(s)['wind'],segments=16)
    f=d.flow
    ref=next(r for r in read(E/'profile-capacity.json') if r['seed']==s)
    assert f.key==ref['flow'] and fingerprint(m)==ref['surface']
    assert d.n==ref['steps']
    assert isinstance(f,ProfileFlow)
    f.prepare(d.dt)
    rng=np.random.default_rng(576172)
    cases=[]
    for phase in (0.,.03125,.2947,.5,.884,1.):
        c,b,_,_=d.thermal.column(phase,d.dt)
        lo,hi=c.capacity*b,c.capacity*(1.-b)
        profile=Profile.from_thermal(d.thermal,phase)
        assert np.allclose(lo.ravel(),profile.low,rtol=0.,atol=1.e-10)
        rates=[(lo,hi),(lo*0,hi),(lo,hi*0),(lo*rng.uniform(size=lo.shape),hi*rng.uniform(size=hi.shape)),
               (lo*(rng.random(lo.shape)<.002),hi*(rng.random(hi.shape)<.002)),(lo*0,hi*0)]
        diff=0.
        point=0.
        budget=0.
        for k,(u,v) in enumerate(rates):
            share,h,_=f.lift.apply(f.lift.interpolated(phase),(u/lo).ravel()[f.src])
            a,hh,hl,lh,ll=f.sections(lo,hi,h,phase)
            correct=profile.portions(f.i,a,f.receiver)
            diff=max(diff,max(float(abs(aa-bb).max()) for aa,bb in zip((hh,hl,lh,ll),correct,strict=True)))
            fresh=f.transfer(u,v,lo,hi,share,h,phase,d.dt)
            direct_test=direct(f,d.dt,profile,h,u,v)
            for raw,expected in zip(fresh,direct_test,strict=True):
                point=max(point,float(abs(raw-expected).max()))
                assert raw.min()>=0. and np.isfinite(raw).all()
            res=float(abs(sum(t.sum() for t in fresh)-(u.sum()+v.sum()))/N)
            budget=max(budget,res)
            if k==0 and phase in (0.,1.):
                checked=ref['records'][int(phase)]
                allowed=(hh+hl+lh+ll)[f.rise]*f.f/a[f.rise]
                assert np.isclose(allowed.sum()/N,checked['availableKgM2Mean'],rtol=0.,atol=1.e-12)
                old=f.f*(share*lo.ravel()[f.src]/f.alo[f.src]+(1.-share)*hi.ravel()[f.src]/f.ahi[f.src])
                assert (old>allowed+1.e-10).sum()==checked['over']
            if k==5:
                assert not fresh[0].any() and not fresh[1].any()
        assert point<1.e-10 and diff<1.e-10 and budget<1.e-10
        cases.append(dict(phase=phase,integral=diff,direct=point,balance=budget,cases=len(rates)))
    invalid=0
    for func in [lambda:f.prepare(2*f.limit),lambda:f.column.knots(-1.),
                 lambda:f.column.bottom(f.column.knots(0.),f.link,-np.ones(len(f.link)))]:
        try:
            func()
        except ValueError:
            invalid+=1
        else:
            raise AssertionError('missing profile rejection')
    return dict(seed=s,surface=fingerprint(m),flow=f.key,n=d.n,faceBound=d.stats['faceBound'],
                cases=cases,negative=invalid,audit=f.audit)


if __name__=='__main__':
    tests()
    p=Planet()
    print(json.dumps([run(p,Path(sys.argv[1]),int(s)) for s in sys.argv[2:]],indent=1))
