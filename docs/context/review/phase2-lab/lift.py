"""Saturated-donor comparison principle for retained two-layer water transport."""
from pathlib import Path
import json
import sys
import numpy as np
from scipy import sparse
from roots import ALL,CONFIRMED,snapshot
from simulation import inputs,SHAPE,Planet
from calendar5 import Schedule
from vertical import Exchange,LOW
from pin import KM


def potential(T,capacity,b,dt):
    # Positive map after clipping the source and before precipitation by convection.
    C=Exchange(capacity,b,dt,1000.)
    post=C.mix(T@C.lo,T@C.hi)
    rain=np.maximum(post[0]-C.lo,0)+np.maximum(post[1]-C.hi,0)
    return rain


def validate(T,a):
    n=len(a)
    if T.shape!=(n,n) or np.any(a<=0) or not np.isfinite(a).all() or T.data.min()<0:
        raise ValueError('invalid carrier')
    assert np.allclose(T@a,a,atol=2.e-8,rtol=0.)
    assert np.allclose(np.array(T.sum(0)),1.,atol=3.e-12,rtol=0.)
    return max(abs(T@a-a))


def report(p,q,s):
    m,x,obs,w=snapshot(p,q,s)
    z=np.maximum(x['z'],0)*KM
    init=inputs(s)
    sched=Schedule(p,x['z'].reshape(SHAPE),init['wind'],'cosine',1)
    assert sched.summary()==m['forcing'] and m['flow']==sched.stats and init['streams']==m['streams']
    dt,n=sched.dt,sched.n
    a=sched.pivotMass.ravel()/LOW
    flow=sched.flow
    flow.advance(a,dt)
    T=flow.op.tocsr()
    # Adjoint reversal with respect to the stationary carrier measure.
    rev=(sparse.diags(a)@T.T@sparse.diags(1./a)).tocsr()
    error=max(validate(T,a),validate(rev,a))
    diag=sparse.eye(len(a),format='csr')
    i,j,v=sparse.find(T)
    peak=int(obs['precip'][8:].sum(0).argmax())
    parts=[]
    for k in (0,2):
        c,b,_,_=sched.step(k,0)
        cap=c.capacity.ravel()
        share=b.ravel()
        stock=Exchange(c.capacity,b,dt,1000.)
        x0,y0,accepted,formed=stock.advance(flow,stock.lo,stock.hi,np.zeros_like(stock.lo))
        assert not np.any(accepted)
        budget=float(abs(x0.sum()+y0.sum()+formed.sum()-cap.sum()))
        assert budget<1.e-8
        potential0=potential(T,cap,share,dt)
        assert np.allclose(potential0,formed.ravel(),atol=1.e-12,rtol=1.e-13)
        # Possible excess on entering the constant quarter from the last changing step.
        prev,u,_,_=sched.step((k-1)%4,n-1)
        lo,hi=stock.mix(u*prev.capacity,(1-u)*prev.capacity)
        start=(np.maximum(lo-stock.lo,0)+np.maximum(hi-stock.hi,0)).ravel()
        limit=n*potential0+start
        actual=obs['condensation'][8+k]-obs['convective'][8+k]
        assert actual.min()>=-1.e-10
        violation=actual-limit
        if violation.max()>1.e-7:
            raise ValueError(('condensation violates upper bound',k,violation.argmax(),violation.max()))
        constant=a*(cap.sum()/a.sum())
        fixed=np.full_like(share,float(np.average(share,weights=cap)))
        assert np.isclose(constant.sum(),cap.sum(),rtol=1.e-14)
        counter={}
        for name,transfer,capacity,fraction in [('current',T,cap,share),('opposite',rev,cap,share),
                    ('uniformSpecific',T,constant,share),('uniformFraction',T,cap,fixed),
                    ('both',T,constant,fixed),('stationary',diag,cap,share),('restored',T,cap,share)]:
            v1=potential(transfer,capacity,fraction,dt)
            if name in ('stationary','both'):
                assert v1.max()<2.e-10
            if name=='restored':
                assert np.array_equal(v1,potential0)
            counter[name]=dict(maxCell=int(v1.argmax()),maxKgM2=float(v1.max()),meanKgM2=float(v1.mean()),
                               atPeakKgM2=float(v1[peak]))
        # Decomposition by entering face. Duplicate polar faces with the same two centres
        # are represented by their summed transport. Bilateral contributions keep their signs.
        flowMass=v*a[j]
        difference=flowMass*((cap[j]/a[j])-(cap[i]/a[i]))
        received=np.bincount(i,difference,minlength=len(a))
        assert np.allclose(received,T@cap-cap,atol=2.e-10,rtol=0.)
        incoming=(difference>0)&(i!=j)
        def share_of_positive(eligible):
            return float(difference[incoming&eligible].sum()/difference[incoming].sum())
        at=np.flatnonzero((i==peak)&(i!=j))
        sources=[dict(donor=int(j[f]),height=float(z[j[f]]),kgM2=float(difference[f]),
                    airKgM2=float(flowMass[f])) for f in at]
        observed=float(actual[peak])
        parts.append(dict(season=k,peakExposureKgM2=observed,ceilingKgM2=float(limit[peak]),
            ratio=float(observed/limit[peak]) if limit[peak]>0 else None,
            entryKgM2=float(start[peak]),largestViolation=float(violation.max()),budget=budget,
            ascent=share_of_positive(z[j]<z[i]),bothSea=share_of_positive((z[i]==0)&(z[j]==0)),
            upstream=sources,step=counter))
    print(s,[round(r['ratio'],4) if r['ratio'] is not None else None for r in parts],file=sys.stderr,flush=True)
    return dict(seed=s,origin=CONFIRMED[s]['origin'],peak=peak,km=float(z[peak]),
                airError=float(error),steps=n,dt=dt,parts=parts)


if __name__=='__main__':
    p=Planet()
    cases=tuple(map(int,sys.argv[2:])) or ALL
    print(json.dumps([report(p,Path(sys.argv[1]),s) for s in cases],indent=1,allow_nan=False))
