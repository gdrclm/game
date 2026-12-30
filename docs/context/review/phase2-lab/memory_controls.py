"""Isolate physical context, random address, marginal law, and continuity at a calendar seam."""
import numpy as np
from pathlib import Path
import sys,json
from scipy.special import ndtr
from memory_events import spatial,retrieve,centers,SITES,SLOTS,read,E,source,tag,path,content,response,FEATURE_NAMES,ANNUAL
from wind_memory import VERSION,METHODS
from wind_clock import ranks
from wind_compare import autoregress
from blocks import WIDTH


def trial(root):
    t,tab=retrieve(root)
    state=source(root,2017)
    seed=read(E/'wind3.json')['seed']
    xyz,w=centers(SITES)
    ids=np.arange(0,len(SITES),19)
    z=spatial(seed,3,xyz[ids])
    rho=read(E/'synoptic-cov.json')['lags']['1']
    native=spatial(seed,3,xyz[ids],native=True)
    assert np.array_equal(ndtr(autoregress(native,rho)).reshape(-1,WIDTH),ranks(seed,xyz[ids]))
    assert not np.array_equal(native,z)
    assert np.array_equal(spatial(seed,3,xyz[ids[::-1]]),z[::-1])
    assert not (spatial(seed^1,3,xyz[ids])==z).all(axis=1).any()
    assert not (spatial(seed,4,xyz[ids])==z).all(axis=1).any()
    x=state['x'][ids].reshape(-1,len(FEATURE_NAMES))
    negatives=[]
    def reject(k,f,*args):
        try:
            f(*args)
        except (ValueError,TypeError):
            negatives.append(k)
        else:
            raise AssertionError(k)
    for k,j,bad in [('temperature',0,0.),('vapour',1,-1.),('pressure',2,np.inf),
                    ('speed',3,-.1),('latitude',4,1.001),('season',5,0.2),('medium',7,1.5),
                    ('neighbour',8,np.nan)]:
        u=x.copy()
        u[0,j]=bad
        reject(k,tag,u,t,tab,'present')
    u=x.copy()
    u[0,7]=1. if x[0,7]==0 else 0.
    reject('shifted class',tag,u,t,tab,'present')
    reject('incomplete',tag,x[1:],t,tab,'all')
    reject('unknown policy',tag,x,t,tab,'fake')
    reject('unordered years',response,t,tab,x,z[:2],'all')
    dummy=np.zeros((1,ANNUAL))
    for label,q in [('nan',np.nan),('explosive',1.),('bad inverse',-1.)]:
        reject(label,path,z[:1],dummy,np.array([q]))
    reject('unsigned address',spatial,-1,3,xyz[ids])
    controls={}
    for method in METHODS:
        def draw(q=x,e=z):
            return response(t,tab,q,e,method).reshape(len(ids),ANNUAL,WIDTH)
        raw=draw()
        assert np.array_equal(draw(x.reshape(len(ids),-1,x.shape[1])[::-1].reshape(x.shape),z[::-1])[::-1],raw)
        # Shift one fixed block only on alternate sites. No time, year or Earth coordinates enter the lookup.
        h=ANNUAL//2
        place=np.arange(0,len(ids),2)*ANNUAL+h
        donor=(place+ANNUAL*(len(ids)//2)+ANNUAL//2)%len(x)
        impact={}
        for b,name in enumerate(FEATURE_NAMES):
            if b in (6,7):
                continue
            q=x.copy()
            k=slice(5,7) if b==5 else b
            q[place,k]=x[donor,k]
            result=draw(q)
            changed=(result!=raw).any(2)
            assert not changed[1::2].any() and not changed[:,:h].any()
            assert changed[:,h].any(),name
            impact['season' if b==5 else name]=[int(changed[:,h].sum()),int(changed[:,h+1:].sum())]
        q=x.copy()
        q[:,7]=np.roll(x[:,7],ANNUAL)
        diff=(draw(q)!=raw).any(2)
        assert not diff[(q[::ANNUAL,7]==x[::ANNUAL,7])].any()
        assert np.array_equal(raw,draw())
        controls[method]=dict(effected=impact,surface=int(diff.sum()),restored=True,stamp=content(dict(raw=raw)))
    # Closed form impulse across one boundary, including the zero-memory counterfactual.
    z0=np.zeros((1,SLOTS))
    z0[0,WIDTH-1]=1.
    co=np.full_like(dummy,.5)
    b=path(z0,co,np.array([.25]))
    assert b[0,WIDTH-1]==np.sqrt(.75) and b[0,WIDTH]==.25*b[0,WIDTH-1]
    assert b[0,WIDTH+1]==.5*b[0,WIDTH] and not b[0,:WIDTH-1].any()
    assert not path(z0,co,np.zeros(1))[0,WIDTH:].any()
    assert (tab['cdf'][:,-1]==1.).all() and (np.diff(tab['cdf'])>=0).all()
    # Analytic preservation of variance for every fitted coefficient.
    a=np.r_[tab['rho'],tab['across'].ravel()]
    error=np.max(abs(a*a+np.sqrt(1.-a*a)**2-1.))
    assert error<3.e-16
    return dict(version=VERSION,source=content(state),law=content(tab),negative=negatives,controls=controls,
                sites=len(ids),sampler=content(dict(z=z)),radiusDelta=float(np.max(abs(z-native))),varianceError=float(error),impulse=b[0,WIDTH-1:WIDTH+2].tolist())


if __name__=='__main__':
    print(json.dumps(trial(Path(sys.argv[1])),indent=1,allow_nan=False))
