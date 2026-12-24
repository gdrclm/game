"""Physical controls for recession evidence and negative cases for its observation."""
from pathlib import Path
from types import SimpleNamespace
import json
import numpy as np
from ledger5 import (Ledger,Recession,State,masks,decode,content,confirm,ZERO,SHAPE,
                     DAY,N,FORMAT,VERSION,NAMES,fingerprint,observed_t)


def reject(call):
    try:
        call()
    except (ValueError,ArithmeticError):
        return 1
    raise AssertionError('missing rejection')


def drydown():
    # A descending outlet, a cold supply pulse and an independent upslope pulse.
    end=np.nextafter(1.,0.)
    d,l,s=[x.ravel() for x in np.meshgrid(
        [0.,1.e-12,.002,.013,.1,.4,.5,.75,end,1.],
        [0.,1.e-320,1.e-190,.35,1.,1.e7],
        [0.,1.e-320,1.e-190,.35,1.,1.e7],indexing='ij')]
    trials=0
    wet=0
    for fraction in (0.,.05,1.):
        bound=Recession(l,s,d)
        film=l.copy()
        carry=s.copy()
        for j in range(1024):
            film-=film*fraction
            direct=film*d
            send=carry*d
            carry-=send
            carry+=direct
            film-=direct
            trials+=len(send)
            wet+=int(np.sum(send>0))
            assert not bound.advance(send).any()
            assert np.all(film<=bound.film) and np.all(carry<=bound.stream)
    q=np.array([.01,.5,.75,1.])
    pulse=[]
    for source in ('film','upstream'):
        v=np.zeros_like(q)
        f=v.copy()
        b=Recession(f,v,q)
        for j in range(8):
            send=v*q
            if j==2 and source=='film':
                f+=1.
            v-=send
            v+=q*f
            f-=q*f
            if j==2 and source=='upstream':
                v+=1.
            excess=b.advance(send)
            if j<=2:
                assert not excess.any()
            if j==3:
                response=q**2 if source=='film' else q
                assert np.allclose(excess,response,rtol=3e-16,atol=0)
                pulse.append(excess.tolist())
            assert np.all(excess<=send)
    bad=0
    for badrow in [[-1.],[np.nan],[np.inf],[1.01]]:
        bad+=reject(lambda:Recession(np.ones(1),np.ones(1),np.array(badrow)))
    for x in [np.array([np.nan]*4),np.zeros(1),-np.ones(4)]:
        bad+=reject(lambda:b.advance(x))
    return dict(steps=trials,nonzero=wet,falseNew=0,fromFilm=pulse[0],fromStream=pulse[1],rejected=bad)


def synthetic():
    n=3
    dt=90*DAY/n
    clock=SimpleNamespace(number=0)
    src=np.array([0,2])
    tau=np.array([dt,3*dt])
    g=SimpleNamespace(donor=src,tau=tau)
    original=State.initial(np.zeros(SHAPE))
    original.land.flat[0]=1.
    original.stream.flat[2]=.25
    original.liquid.flat[4]=1.
    original.lake.flat[5]=.5
    stock=sum(original.stocks().values())
    t=np.full(SHAPE,ZERO)
    driver=SimpleNamespace(n=n,dt=dt,method='cosine',pivots=[(SimpleNamespace(t=t),)]*4,
        lookup=np.arange(N).reshape(SHAPE),cache={i:np.array([t.ravel()+i-1]) for i in range(n)})
    log=Ledger()
    s=log.attach(original,clock,g,driver)
    assert tuple(vars(s))==tuple(vars(original))
    assert np.shares_memory(s.land,original.land)
    before=content(vars(s))
    s.check(stock)
    assert before==content(vars(s))
    d=log.d
    bad=reject(lambda:log.attach(original,clock,g,driver))
    missing=Ledger()
    missed=missing.attach(original,clock,g,driver)
    clock.number=2
    bad+=reject(lambda:missed.check(stock))
    s.land.flat[5]=.1
    s.lake.flat[5]-=.1
    clock.number=8*n
    missing.last=8*n-1
    bad+=reject(lambda:missed.check(stock))
    s.land.flat[5]=0.
    s.lake.flat[5]=.5
    o={name:np.zeros((12,N)) for name in ('runoff','streamDays','lakeDays','lake','open')}
    w={'warmSeconds':np.zeros((12,N))}
    for j in range(12*n):
        clock.number=j+1
        if j>=8*n:
            k=j//n
            warm=(observed_t(driver,k-8,j%n).ravel()>=ZERO)
            land=s.land.ravel()
            old=s.stream.ravel()
            send=old[src]*d
            direct=land[src]*d
            old[src]-=send
            old[src]+=direct
            land[src]-=direct
            if j==8*n+1:
                s.stream.flat[2]+=.25
                s.liquid.flat[4]-=.25
            s.liquid.flat[4]+=send.sum()
            w['warmSeconds'][k]+=warm*dt
            o['runoff'][k,src]+=send
            o['streamDays'][k,src]+=(send>0)*warm[src]*(dt/DAY)
            o['lakeDays'][k,5]+=warm[5]*dt/DAY
            o['lake'][k]=s.lake.ravel()
            o['open'][k]=warm*s.liquid.ravel()
        prior=content(vars(s))
        s.check(stock)
        s.check(stock)
        assert content(vars(s))==prior
    assert np.sum(log.fields['renewed'][0])>0
    assert not np.any(log.fields['renewed'][1:])
    m=dict(version=VERSION,steps=n,mode='cosine-1',seed=1,forcing=dict(seconds=dt))
    fields=dict(tick=log.tick,**log.fields)
    proof=dict(format=FORMAT,names=list(NAMES),version=VERSION,source=fingerprint(m),seed=1,
               mode='cosine-1',steps=n,subnormal=0,hash=content(fields))
    assert confirm(proof,fields,m,o,w)
    bad+=reject(lambda:confirm(proof,fields,dict(m,seed=2),o,w))
    bad+=reject(lambda:confirm(proof,dict(fields,tick=log.tick[:-1]),m,o,w))
    bad+=reject(lambda:confirm(proof,dict(fields,tick=log.tick[::-1]),m,o,w))
    for k,i,j in [('tick',0,1),('out',0,2),('startFilm',2,0)]:
        copy=fields[k].copy()
        copy[i,j]+=1
        corrupted=dict(fields,**{k:copy})
        bad+=reject(lambda:confirm(proof,corrupted,m,o,w))
        if k!='startFilm':
            bad+=reject(lambda:confirm(dict(proof,hash=content(corrupted)),corrupted,m,o,w))
    assert confirm(proof,fields,m,o,w)
    return dict(hash=proof['hash'],rejected=bad,unchanged=True,steps=log.last)


if __name__=='__main__':
    print(json.dumps(dict(bounds=drydown(),protocol=synthetic()),indent=1,allow_nan=False))
