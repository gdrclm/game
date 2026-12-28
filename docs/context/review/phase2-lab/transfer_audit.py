"""Distinguish a tree address, empirical margins and the physical class of its donors."""
from pathlib import Path
import sys
import json
import numpy as np
from wind_native import Planet,build,verify,PROFILE,MODE,E,law,moments,diagnose,read,content
from weather_archive import source,FEATURE_NAMES
from wind_load import pressures
from wind_law import decode


def inspect(x,table,dist,expected=None):
    n=len(x)
    indices=decode(table,x)
    low=dist['low'][indices]
    high=dist['high'][indices]
    wrong=np.maximum.reduce([low-x,x-high,np.zeros_like(x)])
    off=wrong>0.
    beyond=(x<table['low'])|(x>table['high'])
    assert (off>=beyond).all()
    z=wrong/(table['high']-table['low'])
    missing=(np.where(x[:,7]==1.,dist['land'][indices],dist['marine'][indices])==0.)
    assert np.isin(x[:,7],[0.,1.]).all()
    # Endpoint extension is an investigation only. Always keep the measured coordinates.
    inside=np.clip(x,table['low'],table['high'])
    idx=decode(table,inside)
    devs=z.max(1)
    def summary(a):
        if not a.any():
            return None
        r=dict(n=int(a.sum()),avg=float(dist['peak'][indices[a]].mean()))
        if expected is not None:
            err=dist['peak'][indices[a]]-expected[a]
            r.update(target=float(expected[a].mean()),bias=float(err.mean()),
                     rmse=float(np.sqrt((err**2).mean())))
        return r
    return dict(blocks=n,off=int(off.any(1).sum()),beyond=int(beyond.any(1).sum()),
            contributors=off.sum(0).tolist(),limits=wrong.max(0).tolist(),
            beyondContributors=beyond.sum(0).tolist(),changed=int((idx!=indices).sum()),
            largest=np.quantile(devs,[0,.25,.5,.75,.9,.95,.99,1.]).tolist(),
            missing=int(missing.sum()),noPure=[dict(leaf=int(i),count=int((indices==i).sum()),
                landFractionRange=[float(dist[k][i,7]) for k in ('low','high')]) for i in np.unique(indices[missing])],
            subsets=dict(inside=summary(~off.any(1)),outside=summary(off.any(1)),
                edge=summary(beyond.any(1)),ground=summary(off[:,7:].any(1)),
                thermodynamic=summary(off[:,:4].any(1)),season=summary(off[:,4:7].any(1))))


def main(out):
    table=law(out)
    dist,_=moments(out,table)
    result=dict(features=FEATURE_NAMES,law=content(table),moments=content(dist),reference={},worlds=[])
    a=source(out,2017)
    sector=np.arange(len(a['dry']))>=96*64
    for name,cells in dict(sea=a['dry']==0.,sector=(a['dry']==0.)&sector,
                           dry=a['dry']==1.).items():
        ctx=a['x'][cells].reshape(-1,len(FEATURE_NAMES))
        target=pressures(a['speed'][cells].reshape(-1,40))['peak']
        result['reference'][name]=inspect(ctx,table,dist,target)
    del a
    p=Planet()
    for trial in read(E/'wind-native.json'):
        seed=trial['seed']
        m,x,o,_,_,atlas,_=verify(p,out,seed,version=PROFILE,mode=MODE)
        q=build(p,m,x,o,atlas)
        assert content(dict(ctx=q))==trial['signature']
        record=dict(seed=seed,source=trial['signature'])
        for name,cells in dict(water=x['z']<=0.,land=x['z']>0.).items():
            measured=inspect(q[cells].reshape(-1,len(FEATURE_NAMES)),table,dist)
            assert all(measured[a]==trial[name][b] for a,b in
                       [('off','remote'),('beyond','outside'),('blocks','blocks'),('missing','missing')])
            record[name]=measured
        result['worlds'].append(record)
    return result


if __name__=='__main__':
    print(json.dumps(main(Path(sys.argv[1])),indent=1,allow_nan=False))
