"""Independent quadrature and one-window rollback before multi-year runs."""
from pathlib import Path
import math
import sys
import json
import numpy as np
from lab5 import VERSION,LAB4,PRIOR,BLIND
from calendar5 import METHODS,WEIGHTS,Schedule,discrepancy,weights,smooth
from phaseclock import restore
from proof4 import read,unpack,load,fingerprint,reject
from pin import SHAPE
from simulation import inputs,Planet,grid,Basins,N,KGM,integrate,signature,check_budget


def shape():
    for a in (np.nan,np.inf,-np.inf):
        reject(smooth,a)
    for n,v in [(0,'linear'),(1.5,'cosine'),(False,'cosine'),(5,'arbitrary')]:
        reject(weights,n,v)
    assert np.allclose([smooth(t) for t in (0,1,1.5,2,3,3.5,4)],[0.,0.,.5,1.,1.,.5,0.],rtol=0.,atol=1.e-16)
    pts,w=np.polynomial.legendre.leggauss(12)
    out={}
    for n in (1,2,3,7,360,647,750,1294,1500):
        c=weights(n,'cosine')
        assert np.allclose(c.mean(1),WEIGHTS,atol=5.e-16,rtol=0.)
        assert np.array_equal(c[1,::-1],c[3]) and np.allclose(1-c[1],c[3],rtol=0,atol=2.e-16)
        direct=np.array([sum(b*smooth(1+(j+.5+a*.5)/n) for a,b in zip(pts,w))/2 for j in range(n)])
        err=np.max(abs(c[1]-direct))
        assert err<1.e-15
        fine=weights(n*2,'cosine')
        diff=np.max(abs(fine.reshape(4,n,2).mean(-1)-c))
        assert diff<1.e-15
        bound=float(np.max(abs(np.diff(c.ravel(),append=0.))))
        assert bound<=math.pi/(2*n)
        out[n]=dict(nested=float(diff),gauss12=float(err),peak=bound)
        for method in METHODS:
            y=weights(n,method)
            assert np.allclose(y.mean(1),WEIGHTS,rtol=0,atol=5.e-16)
    return out


def restore_span(p,y,seed,steps=6):
    pinned=read(LAB4/'evidence'/f'{seed}-proof.json')['identity']
    m,x,o=load(p,y,seed,pinned=pinned)
    n=m['steps']
    inp=inputs(seed)
    z=x['z'].reshape(SHAPE)
    driver=Schedule(p,z,inp['wind'],'cosine',1)
    assert n==driver.n and m['flow']==driver.stats
    reject(driver.step,-1,0)
    reject(driver.step,1,n)
    reject(driver.step,2,False)
    reject(driver.pack,np.nan)
    residuals={}
    for k in (0.,.0375,.125,.5,.75,.9,1.):
        ref=driver.thermal.column(k,driver.dt)
        fast=driver.unpack(driver.pack(k))
        residuals[str(k)]=discrepancy(fast,ref)
        if k in WEIGHTS:
            discrepancy(ref,driver.pivots[WEIGHTS.index(k)])
        tropics=driver.thermal.m==0
        assert np.allclose(ref[0].capacity[tropics],driver.pivots[0][0].capacity[tropics],rtol=2.e-14)
    events=unpack(y/'joint'/f'{seed}-weather.npz')['events']
    base=next(q for q in read(LAB4/'evidence/phaseclock.json') if q['seed']==seed)
    assert base['identity']==pinned
    total=KGM*m['W']['equivalentDepth']*N
    trials=[]
    for idx in (1,3):
        trace=next(q for q in base['spans'] if q['index']==idx)['results'][1]['trace']
        archive=unpack(y/'repeat'/f'{seed}-before-{idx}.npz')
        def window(old):
            g=grid(p,z,driver.flow,(z<=0).astype(float))
            basin=Basins(p,z,g.down,g.wet)
            state,clock=restore(g,n,archive,idx,m['seasons'][idx]['start'])
            rows=[]
            for j in range(steps):
                c,b,parts,mass=driver.pivots[idx] if old else driver.step(idx,j)
                start=state.stocks()
                obs,worst=integrate(state,g,c,b,n,basin,parts,mass,clock,steps=1)
                check=check_budget(start,state,obs,total)
                assert abs(check['residual'])<=1e-9 and worst/total<=1e-9
                peak=float(obs['maxRate'].max())
                count=int(obs['rain_onsets'].sum())
                if old:
                    assert np.array_equal(clock.history[-1],events[idx*n+j])
                    assert trace[j]['peak']==peak and trace[j]['starts']==count
                rows.append(dict(step=j,peak=peak,starts=count,budget=worst/total,
                         water=float((obs['rain']+obs['snowfall']).mean())))
            return dict(trace=rows,end=signature(state,g,clock))
        a,b=window(True),window(False)
        assert window(True)==a and window(False)==b and a['end']!=b['end']
        trials.append(dict(season=idx,old=a,continuous=b,restored=True))
    return dict(seed=seed,original=pinned,initial=m['seasons'][0]['start'],profile=driver.summary(),
                errors=residuals,windows=trials,stableSources=True)


if __name__=='__main__':
    result=dict(version=VERSION,new=BLIND,time=shape())
    if len(sys.argv)>1:
        p=Planet()
        result['windows']=[restore_span(p,Path(sys.argv[1]),s) for s in (1168653571,2027808484)]
    print(json.dumps(result,allow_nan=False,indent=1))
