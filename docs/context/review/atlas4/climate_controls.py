"""Common-support pulse comparisons, snow budgets and independent event clocks."""
from pathlib import Path
from types import SimpleNamespace
import json
import numpy as np
from settings import HERE
from pin import DX,DAY,columns,digest
from carrier import project
from weather import transfer
from vertical import lower_fraction, specific
from exchange4 import profile, Overturn, Snow, Clock, eventMasks, ZERO, CP, LS, LV
from experiments import strip as baseline


def strip(r,shape,mirror=False,water=.9,rate=4.,fast=False,sub=1,levels=(1,2,3,4)):
    h=np.zeros((1,64*r))
    if shape=='ridge':
        h[:,24*r:28*r]=3
    frac=np.zeros_like(h)
    frac[:,10*r:18*r]=water
    if mirror:
        h,frac=h[:,::-1],frac[:,::-1]
    th=np.ones_like(h)
    a,cols=columns(h,th,h*0+rate)
    c=cols[0]
    b=lower_fraction(h,th,cols,a)[0]
    flow,_=project(a,4*a.min()/a*(-1 if mirror else 1),h*0,DX/r,True)
    dt=DX/(32*sub)
    _,forcing=profile(h,th,cols,dt,levels)
    v=c.capacity*frac
    lo,hi=v*b,v*(1-b)
    cloud,fall,rain,zero=[np.zeros_like(v) for _ in range(4)]
    op=Overturn(c,b,dt,forcing[0],SimpleNamespace())
    kernel=transfer(dt,c.t)
    for _ in range(320*sub):
        lo,hi,taken,j=op.advance(flow,lo,hi,zero)
        if fast:
            q=j
        else:
            cloud,fall,q,_=kernel.advance(flow,cloud,fall,j)
        rain+=q
        assert not taken.any() and min(x.min() for x in (lo,hi,cloud,fall,q))>=0
    err=abs((lo+hi+rain+cloud+fall).sum()-v.sum())/max(1,v.sum())
    avg=(rain[:,::-1] if mirror else rain).reshape(64,r).mean(1)
    assert err<1e-9 and np.isfinite(rain).all() and dt<=flow.limit
    assert np.all(op.amount*LV<=op.energy+1e-9)
    return dict(peak=float(avg.max()),mean=float(avg.mean()),common=avg.tolist(),
                balance=float(err),cfl=dt/flow.limit,vapor=digest(lo,hi),
                cloud=float((cloud+fall).mean()),energy=float(op.energy.mean()),
                convective=float(op.amount.mean()))


def snow():
    t=np.array([250.,263.,273.15,286.,297.])
    c=SimpleNamespace(t=t,p=np.full(5,90000.),exchange=np.full(5,.004))
    model=Snow(c,np.full(5,1150.),3600.)
    reserve=np.full(5,100.)
    dry,power,ts=model.request(t*0,reserve)
    assert np.all(dry>0) and np.all(dry*LS<=power+1e-10)
    assert np.all(ts<=ZERO) and np.all(ts<=t)
    assert np.all(dry<=specific(ts,c.p)*model.ventilation+1e-9)
    assert np.allclose((c.t-ts)*CP*model.ventilation,power,atol=1e-9)
    assert not model.request(t*0,t*0)[0].any()
    assert not model.request(1.01*model.atIce*model.mass,reserve)[0].any()
    cap=model.request(t*0,np.full(5,1e-8))[0]
    assert np.all(cap==1e-8)
    assert np.allclose(dry,model.request(t*0,reserve)[0])
    return dict(T=t.tolist(),interface=ts.tolist(),dry=dry.tolist(),energy=power.tolist(),
                zeroStock=True,saturated=True,limited=True,restored=True)


def events():
    clock=Clock((1,))
    a,b=clock.empty((1,)),clock.empty((1,))
    for w,r,stats in [(0,9,a),(25,0,a),(25,0,b),(0,9,b),(27,0,b)]:
        clock.observe(np.array([r]),np.array([w]),3600.,stats)
    assert a['onsets'][0,0]==0 and a['onsets'][2,0]==1
    assert b['onsets'][2,0]==1 and b['longest'][2,0]==2
    assert b['onsets'][0,0]==1 and b['hours'][2,0]==2
    assert len(clock.history)==5 and clock.open[2][0]
    for v in (np.nan,-1.,np.inf):
        try:
            eventMasks(np.array([v]),np.array([0]))
        except ValueError:
            continue
        raise AssertionError('missing trigger')
    return dict(crossing=True,leftCensored=True,rightCensored=True,independent=True,badInput=True)


def invalid():
    from hydro4 import integrate
    z=np.zeros((1,2))
    t=np.ones_like(z)
    a,cols=columns(z,t,4*t)
    b=lower_fraction(z,t,cols,a)[0]
    v=SimpleNamespace(flow=SimpleNamespace(limit=90*DAY-1.))
    bad=[lambda:integrate(None,v,None,None,1,None,None,None,None),
         lambda:profile(z,t,cols,-1.),
         lambda:profile(z,t,cols,1.,(3,3)),
         lambda:profile(z,t,cols,1.,(3,2)),
         lambda:profile(z,t,cols,1.,(1,20)),
         lambda:Overturn(cols[0],b,1.,[(t*.5,t,t)],v),
         lambda:Overturn(cols[0],b,1.,[(t,t,t*2)],v),
         lambda:Overturn(cols[0],b,1.,[(t,t*np.nan,t)],v),
         lambda:Clock(t.shape).observe(t,t,0.,{})]
    for case in bad:
        try:
            case()
        except ValueError:
            continue
        raise AssertionError('unbounded climate input')
    return len(bad)


def checks():
    res=[]
    for shape in ('flat','ridge'):
        prev=None
        for r in (1,2,4,8):
            a=strip(r,shape)
            if r<=4:
                single=strip(r,shape,levels=(3,))
                old=baseline(r,shape)
                assert np.allclose(old['bins'],single['common'],atol=1e-10)
            mirror=strip(r,shape,mirror=True)
            assert np.allclose(a['common'],mirror['common'],atol=1e-9)
            assert strip(r,shape,water=0.)['mean']==0
            assert not strip(r,shape,rate=0.)['convective']
            instant=strip(r,shape,fast=True)
            assert instant['vapor']==a['vapor']
            assert np.isclose(instant['mean'],a['mean']+a['cloud'])
            assert strip(r,shape,water=1.)['convective']>0
            half=strip(r,shape,sub=2)
            step=lambda u:float(np.abs(np.array(u['common'])-a['common']).sum()/max(sum(a['common']),1e-20))
            res.append(dict(shape=shape,r=r,base=a,previous=single['peak'] if r<8 else None,
                            half=half['peak'],timeL1=step(half),spaceL1=step(prev) if prev else None,
                            zero=True,reverse=True,instant=True,restored=True))
            assert strip(r,shape)==a
            prev=a
    return dict(snow=snow(),events=events(),invalid=invalid(),profiles=res)


if __name__=='__main__':
    print(json.dumps(checks(),allow_nan=False,indent=1))
