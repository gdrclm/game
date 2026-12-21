"""Common-support moisture interventions. Physical trials, no game inputs."""
from pathlib import Path
from types import SimpleNamespace
import json,sys
import numpy as np
from pin import DX,DAY,KM,SHAPE,digest,columns
from sphere import Planet
from vertical import lower_fraction,LOW
from carrier import project
from weather import transfer,atmosphere
from convective import Moist,onset,profiles
from band import run as legacy
from heritage import build,origin,solve,free,REFERENCE


def pulse(f,c,b,v,initial_b,n,dt,forcing,fast=False):
    assert dt<=f.limit
    exchange=Moist(c,b,dt,1000.,forcing,SimpleNamespace())
    kernel=transfer(dt,c.t)
    lo,hi=v*initial_b,v*(1-initial_b)
    cloud,fall,rain,zero=[np.zeros_like(v) for _ in range(4)]
    for _ in range(n):
        lo,hi,taken,j=exchange.advance(f,lo,hi,zero)
        if fast:
            p=j
        else:
            cloud,fall,p,_=kernel.advance(f,cloud,fall,j)
        rain+=p
        assert not taken.any() and min(x.min() for x in (lo,hi,cloud,fall,p))>=0
    error=abs((lo+hi+cloud+fall+rain).sum()-v.sum())/max(1,v.sum())
    assert error<1e-9 and np.isfinite(rain).all()
    return rain,dict(peak=rain.max(),mean=rain.mean(),fractionCFL=dt/f.limit,
        balance=error,suspended=cloud.mean(),falling=fall.mean(),convective=exchange.amount.mean(),
        vapor=digest(lo,hi),rain=digest(rain))


def strip(r,shape,mirror=False,water=.9,rate=4.,fast=False,sub=1):
    h=np.zeros((1,64*r))
    if shape=='ridge':
        h[:,24*r:28*r]=3
    thermal=np.ones_like(h)
    fraction=np.zeros_like(h)
    fraction[:,10*r:18*r]=water
    if mirror:
        h,fraction=h[:,::-1],fraction[:,::-1]
    a,c=columns(h,thermal,h*0+rate)
    _,top=columns(h+3,thermal,h*0+rate)
    b=lower_fraction(h,thermal,c,a)[0]
    f,_=project(a,4*a.min()/a*(-1 if mirror else 1),h*0,DX/r,True)
    dt=DX/(32*sub)
    forcing=onset(c[0],top[0],a*LOW,3000.,dt)
    rain,row=pulse(f,c[0],b,c[0].capacity*fraction,b,320*sub,dt,forcing,fast)
    avg=(rain[:,::-1] if mirror else rain).reshape(64,r).mean(1)
    row.update(commonPeak=avg.max(),bins=avg.tolist())
    return row


def checks():
    rows=[]
    for shape in ('flat','ridge'):
        for r in (1,2,4):
            a=strip(r,shape)
            b=strip(r,shape,True)
            assert np.allclose(a['bins'],b['bins'],atol=1e-9)
            assert strip(r,shape,water=0.)['mean']==0
            control=strip(r,shape,rate=0.)
            old=legacy(r,shape)
            assert np.allclose(control['bins'],old['bins'],atol=1e-10)
            instant=strip(r,shape,fast=True)
            assert instant['vapor']==a['vapor']
            assert np.isclose(instant['mean'],a['mean']+a['suspended']+a['falling'])
            # Fully saturated pulse as a separate positive control.
            saturated=strip(r,shape,water=1.)
            assert saturated['convective']>0
            rows.append(dict(shape=shape,r=r,base=a,legacy=control['commonPeak'],
                zero=True,reverse=True,instant=instant['mean'],saturated=saturated['convective'],
                half=strip(r,shape,sub=2)['commonPeak']))
    return rows


def climate(d,t):
    p=Planet()
    v=np.load(t/'initial.npz')['vapor']
    w=json.loads((d/'causal-slip/i/2027808484-natural.json').read_bytes())['fields']['prevailingWindField']
    a=build(p,d,0)
    old=origin(d,0)[0]
    base=solve(free(old)-REFERENCE/KM,a['report']['W'])[0].reshape(SHAPE)
    cases=[('cylinder',base),('sphere',a['quiet']),('motion',a['moved']),
           ('magma',a['before']),('coast',a['z']),('wind',a['z']),('restore',a['z'])]
    systems=[atmosphere(p,z,w,legacy=name=='wind')[:3] for name,z in cases]
    n=int(np.ceil(DAY/min(f.limit for f,_,_ in systems)))
    out={}
    for (name,z),(f,cols,b) in zip(cases,systems):
        r,row=pulse(f,cols[0],b[0],v,systems[0][2][0],n,DAY/n,
                    profiles(p,z,cols,n*90)[0])
        if out:
            row['deltaL1FromPrevious']=float(abs(prev-r).sum()/prev.sum())
        prev=r
        out[name]=row
    assert out['restore']['rain']==out['coast']['rain']
    return dict(steps=n,initial=digest(v),interventions=out)


if __name__=='__main__':
    print(json.dumps(dict(band=checks(),actual=climate(*map(Path,sys.argv[1:]))),indent=1,allow_nan=False))
