"""Water-mass checks and isolated marine columns. No world-level calibration."""
import json
import numpy as np
from types import SimpleNamespace
from marine_column import Marine,Overturn,policy,ARMS,ZERO
from profile_exchange import split
from simulation import Planet,DAY,SHAPE
from phaseclock import Thermal
from convective import LV,CP,G,specific


class Still:
    def advance(self,q,dt):
        return q,0.


def samples(speed):
    # Every distinct thermal column on the sphere, no horizontal circulation or height selection.
    p=Planet()
    base=Thermal(p,np.zeros(SHAPE),np.full(SHAPE,speed))
    keys=('m','h','north','z','speed')
    pts=np.column_stack([getattr(base,k).ravel() for k in keys])
    _,row=np.unique(pts,axis=0,return_index=True)
    for k in keys:
        setattr(base,k,getattr(base,k).ravel()[row,None])
    return base


def constructor(c,b,dt,parts,arm,*,land=False):
    ref=SimpleNamespace(wet=np.full(c.t.shape,0. if land else 1.))
    if arm is not None:
        ref.partition=policy(arm)
        return Marine(c,b,dt,parts,ref)
    return Overturn(c,b,dt,parts,ref)


def checks():
    d=samples(3.)
    c,b,parts,mass=d.column(.5,10800.)
    dt=10800.
    initial=c.fraction(dt)*(c.t>=ZERO)
    older=constructor(c,b,dt,parts,None)
    trial=constructor(c,b,dt,parts,'coupled')
    original=constructor(c,b,dt,parts,'coupled',land=True)
    old=constructor(c,b,dt,parts,'partition')
    local=constructor(c,b,dt,parts,'contact')
    assert not trial.request(trial.lo,trial.hi*0.,initial).any()
    assert np.any(old.request(trial.lo,trial.hi*0.,initial)>0.)
    assert np.allclose(trial.request(0.*trial.lo,trial.hi,initial),
                       trial.request(0.*trial.lo,0.*trial.hi,initial),atol=0.,rtol=0.)
    assert np.all(trial.evap[c.t<ZERO]==0.)
    # An almost empty, saturated or transiently supersaturated layer may not create or lose material.
    maxerr=0.
    samples_count=0
    for a in (0.,np.nextafter(0.,1.),.2,.7,1.,1.4):
        for h in (0.,.03,.9,1.,1.25):
            X=trial.lo*a
            Y=trial.hi*h
            req=original.request(X,Y,initial)
            assert np.array_equal(req,np.maximum(c.capacity-(X+Y),0)*initial)
            orig=older.advance(Still(),X,Y,req)
            assert all(np.array_equal(a,b) for a,b in zip(orig,original.advance(Still(),X,Y,req),strict=True))
            assert all(np.array_equal(a,b) for a,b in zip(orig,local.advance(Still(),X,Y,req),strict=True))
            for op in (old,local,trial):
                for quantity in [req,op.request(X,Y,initial),c.capacity*2]:
                    x,y,taken,cloud=op.advance(Still(),X,Y,quantity)
                    assert np.all(taken<=quantity) and all(np.all(v>=0.) for v in (x,y,taken,cloud))
                    assert np.all(x<=trial.lo+1.e-12) and np.all(y<=trial.hi+1.e-12)
                    maxerr=max(maxerr,float(abs(x+y+cloud-X-Y-taken).max()))
                    samples_count+=len(x)
            filled=np.minimum(X+Y,trial.lo+trial.hi)
            target,_=split(filled,trial.lo,trial.hi,trial.k)
            low,high=trial.mix(X,Y)
            ok=X+Y<=trial.lo+trial.hi
            expected=(1-trial.relax)*X+trial.relax*target
            assert np.allclose(low[ok],expected[ok],rtol=1.e-12,atol=1.e-12)
            assert np.allclose(low+high,X+Y,rtol=1.e-12,atol=1.e-12)
    assert maxerr<1.e-10
    for bad in (0.,-1.,1.1,np.nan):
        rule=dict(policy('coupled'),marine=bad)
        try:
            Marine(c,b,dt,parts,SimpleNamespace(wet=np.ones_like(b),partition=rule))
        except ValueError:
            pass
        else:
            raise RuntimeError('invalid exchange')
    return dict(columns=len(c.t),cases=samples_count,peak=maxerr,negative=4)


def parcel(d,season):
    c,b,parts,mass=d.column(season,3600.)
    cutoff=c.capacity*b/mass
    bottom=specific(c.t,c.p)
    assert np.all(cutoff>0)
    # The boundary can be appreciably warmer than the rest of the lower layer.
    # Integrate each part at its own dry level, including the fraction at the 1-km break.
    surface=c.p
    s=np.where(d.north,season,1-season)
    levels=[d.level(k,s) for k in range(5)]
    results=[]
    for depth,(_,trigger,_) in enumerate(parts,1):
        p,t=levels[depth]
        def required(t0,h):
            dry=t0-(1000.*h)*G/CP
            return np.maximum(specific(dry,p),specific(t,p)+(CP*(t-t0)+1000.*h*G)/LV)
        assert np.allclose(trigger,mass*required(c.t,depth),rtol=1.e-13,atol=1.e-13)
        warm=c.t>=ZERO
        result=dict(km=depth,warm=int(warm.sum()),meanFeasible=int(((trigger<cutoff*mass)&warm).sum()),
            boundaryFeasible=int(((trigger<bottom*mass)&warm).sum()))
        p0,t0=levels[0]
        used=np.zeros_like(p0)
        potential=np.zeros_like(p0)
        amount=np.zeros_like(p0)
        for k in range(depth):
            p0,t0=levels[k]
            p1,t1=levels[k+1]
            pressure=np.maximum(p1,surface-G*mass)
            f=(p0-pressure)/(p0-p1)
            width=np.clip(f,0.,1.)
            # Test a uniformly saturated lower reservoir at different pressures.
            for j in range(16):
                u=width*(j+.5)/16
                supply=(1-u)*specific(t0,p0)+u*specific(t1,p1)
                height=depth-k-u
                threshold=required(t0+u*(t1-t0),height)
                w=(p0-p1)*width/(16*G)
                used+=w
                potential+=w*(supply>threshold)
                amount+=w*np.maximum(0.,supply-threshold)
        assert np.all(used<=mass+1.e-9) and np.all(amount<=b*c.capacity+1.e-9)
        result.update(parcelFeasible=int(((potential>0)&warm).sum()),
            participating=float(np.mean((potential/mass)[warm])),excessKg=float(amount[warm].mean()))
        results.append(result)
    return results


def run_column(d,arm,hours,full,days=360):
    dt=hours*3600.
    c,b,parts,mass=d.column(.5,dt)
    op=constructor(c,b,dt,parts,arm)
    sat=(c.t>=ZERO)
    x,y=[q*float(full) for q in (op.lo,op.hi)]
    start=x+y
    applied=np.zeros_like(x)
    deposited=np.zeros_like(x)
    frac=c.fraction(dt)*sat
    tail=np.zeros_like(x)
    bound=0.
    for i in range(days*24//hours):
        request=np.maximum(c.capacity-(x+y),0)*frac if arm is None else op.request(x,y,frac)
        old=x+y
        x,y,taken,h=op.advance(Still(),x,y,request)
        applied+=taken
        deposited+=h
        if i>=(days-30)*24//hours:
            tail+=h
        bound=max(bound,float(abs(old-x-y+taken-h).max()))
    err=abs(x+y-start+deposited-applied)
    assert err.max()<1.e-8 and bound<1.e-10
    assert np.all(applied[~sat]==0.) and np.all(deposited>=0.)
    assert np.all(op.amount*LV<=op.energy+1e-7)
    def mean(v):
        return float(v[sat].mean())
    return dict(arm=arm or 'prior',hours=hours,full=full,columns=int(sat.sum()),meanKg=mean(x+y),
        lower=mean(x/op.lo),upper=mean(y/op.hi),evap=mean(applied),formed=mean(deposited),
        noTail=int(((tail==0)&sat).sum()),nearlyFull=int((((x+y)/c.capacity>=1.-1.e-12)&sat).sum()),
        peak=float(err.max()),local=bound)


if __name__=='__main__':
    d=samples(3.)
    tests=checks()
    r=[run_column(d,arm,h,full) for arm in (None,*ARMS) for h in (6,3) for full in (False,True)]
    print(json.dumps(dict(exchange=tests,parcels=[parcel(d,w) for w in (0.,.5,1.)],stationary=r),indent=1,allow_nan=False))
