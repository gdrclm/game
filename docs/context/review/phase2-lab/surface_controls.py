"""Independent surface selection, seeded path continuity and no future leakage in the rank process."""
import numpy as np
from pathlib import Path
import sys,json
from surface_events import source,get,E,read,content,sample,ranks,SURFACE_CHECK,SITES,centers,spatial
from wind_material import decode_material,KINDS,FEATURE_NAMES,WIDTH,ANNUAL,VERSION,draw


def run(root):
    tab=get(root)
    a=source(root,SURFACE_CHECK)
    saved,=read(E/'surface-independent.json')
    assert saved['source']==content(a) and saved['law']==content(tab) and saved['blind']
    # Preserve the archived realization exactly under address reordering.
    eta=spatial(saved['seed'],SURFACE_CHECK,centers(SITES)[0])
    x=a['x'].reshape(-1,len(FEATURE_NAMES))
    assert content(dict(eta=eta))==saved['noise']
    z=sample(tab,x,eta)
    assert content(dict(series=z))==saved['fingerprints']['material-memory']
    groups,kinds=decode_material(tab,x)
    assert np.array_equal(tab['surface'][groups],kinds)
    assert not set(v['year'] for v in read(E/'wind-material.json')['train'])&{SURFACE_CHECK}
    ids=np.arange(0,len(SITES),17)[::-1]
    sub=x.reshape(len(SITES),ANNUAL,-1)[ids].reshape(-1,len(FEATURE_NAMES))
    baseline=z.reshape(len(SITES),ANNUAL,WIDTH)[ids]
    del eta,z,x,a
    def series(v,seed=saved['seed']):
        return sample(tab,v,spatial(seed,SURFACE_CHECK,centers(ids)[0])).reshape(baseline.shape)
    noise=spatial(saved['seed'],SURFACE_CHECK,centers(ids)[0])
    assert np.array_equal(sample(tab,sub,noise).reshape(baseline.shape),baseline)
    assert not np.any((series(sub,saved['seed']^1)==baseline).all((1,2)))
    hit={}
    selected=(np.arange(0,len(ids),2)*ANNUAL+ANNUAL//2)
    for j,key in enumerate(FEATURE_NAMES):
        if j==6:
            continue
        take=selected
        value=sub.copy()
        col=slice(5,7) if j==5 else j
        if j==7:
            # Switch whole-site material. The chronology carries no internal surface conversion.
            take=(np.arange(0,len(ids),2)[:,None]*ANNUAL+np.arange(ANNUAL)).ravel()
        other=(take+ANNUAL*(len(ids)//2)+(0 if j==7 else ANNUAL//2))%len(value)
        value[take,col]=sub[other,col]
        probe=sample(tab,value,noise).reshape(baseline.shape)
        change=(probe!=baseline).any(2)
        assert not change[1::2].any() and change.any()
        if j!=7:
            assert not change[:,:ANNUAL//2].any() and change[:,ANNUAL//2].any()
        hit['season' if j==5 else key]=dict(sites=int(change.any(1).sum()),blocks=int(change.sum()),
             peak=int((probe.max(2)!=baseline.max(2)).sum()))
    assert np.array_equal(sample(tab,sub,noise).reshape(baseline.shape),baseline)
    bad=[]
    def reject(k,v=sub,n=noise,mode='conditional'):
        try:
            ranks(tab,v,n,mode)
        except ValueError:
            bad.append(k)
        else:
            raise AssertionError(k)
    for j,q in enumerate([0.,-1.,-1.,-1.,2.,4.,.1,1.1,np.nan]):
        probe=sub.copy()
        probe[0,j]=q
        reject('bad '+FEATURE_NAMES[j],v=probe)
    probe=sub.copy()
    probe[0,7]=0. if sub[0,7]!=0. else 1.
    reject('single-slot land change',v=probe)
    reject('unknown memory',mode='stitched')
    reject('truncated clock',n=noise[:,1:])
    reject('changed observation count',v=sub[1:])
    a=noise.copy()
    a[0,0]=np.inf
    reject('nonfinite noise',n=a)
    g=np.arange(len(tab['count']))
    endpoints=draw(tab,g,np.tile(np.linspace(0,1,WIDTH),(len(g),1)))
    assert np.all(np.diff(endpoints,axis=1)>=0)
    assert np.array_equal((tab['cdf']>0).argmax(1),np.floor(endpoints[:,0]*10))
    assert np.array_equal((tab['cdf']==1).argmax(1),np.floor(endpoints[:,-1]*10))
    return dict(version=VERSION,year=SURFACE_CHECK,law=content(tab),subset=len(ids),seed=saved['seed'],
        realization=saved['fingerprints']['material-memory'],effects=hit,negative=bad,restored=True,
        endpointPairs=len(g))


if __name__=='__main__':
    print(json.dumps(run(Path(sys.argv[1])),indent=1,allow_nan=False))
