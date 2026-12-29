"""Independent transfer audit for the climatic pressure only. Original law and training split stay sealed."""
from pathlib import Path
import numpy as np
import sys
import json
from weather_archive import E,TRANSFER,TRAIN,SITES,FEATURE_NAMES,source,split,read,content
from wind_load import pressures,spatial,evaluate
from wind_native import law,moments
from wind_law import decode
from simulation import save

VERSION='lab-pressure-transfer-1'


def recount(out,t,m):
    sources=read(E/'wind-law.json')['train']
    parts=[]
    for year,doc in zip(TRAIN,sources,strict=True):
        a=source(out,year)
        assert content(a)==doc['hash'] and doc['year']==year and year!=TRANSFER
        parts.append(split(a,0,96))
        del a
    x,y,w=[np.concatenate(col) for col in zip(*parts,strict=True)]
    del parts
    h=pressures(y)['peak']
    del y
    i=decode(t,x)
    size=len(m['peak'])
    pure=x[:,7]==0.
    key=np.floor(x[:,0]).astype(int)
    dry=np.zeros(len(h),bool)
    humid=dry.copy()
    for k in np.unique(key[pure]):
        sites=np.flatnonzero(pure&(key==k))
        a=np.argsort(x[sites,1],kind='stable')
        row=sites[a]
        c=np.cumsum(w[row])
        # Include the single sample crossing the quartile in the omitted population.
        dry[row[c-w[row]<.25*c[-1]]]=True
        humid[row[c>.75*c[-1]]]=True
    lat=x[:,4]
    polar=(lat==lat.min())|(lat==lat.max())
    assert np.all(pure[dry|humid])
    def reduced(omit):
        def aggregate(x):
            return np.bincount(i,weights=x*w*(~omit),minlength=size)
        weight=aggregate(np.ones_like(h))
        return np.divide(aggregate(h),weight,out=np.full(size,np.nan),where=weight>0)
    full=reduced(np.zeros_like(dry))
    assert np.array_equal(full,m['peak'])
    result={}
    controls={}
    for name,q in [('low',dry),('high',humid),('edge',polar)]:
        after=reduced(q)
        valid=np.isfinite(after)
        assert np.all((after[valid]>=0)&(after[valid]<=1.))
        assert not valid[np.unique(i[q&~valid[i]])].any()
        controls[name]=dict(removed=int(q.sum()),missing=int((~valid).sum()),maximum=float(np.max(abs(full[valid]-after[valid]))))
        result[name]=after
    return result,controls


def sampling(data):
    a=data['dry']
    sea=a==0.
    land=a==1.
    coast=np.zeros_like(sea)
    coast[sea]=spatial(a.reshape(128,64),SITES[sea])
    sector=SITES//64>=96
    groups=dict(all=np.ones_like(sea),water=sea,dry=land,mixed=~(sea|land),
        shore=coast,north=sea&(SITES%64==63),south=sea&(SITES%64==0),
        sector=sector&sea,sectorShore=sector&coast,sectorDry=sector&land)
    return {k:np.repeat(v,36) for k,v in groups.items()}


def held(out,t,m,r,ref):
    data=source(out,TRANSFER)
    archive=content(data)
    groups=sampling(data)
    x,y,w=split(data,0,128)
    actual=pressures(y)['peak']
    i=decode(t,x)
    pred=m['peak'][i]
    dev=(x<m['low'][i])|(x>m['high'][i])
    off=dev.any(1)
    sea=groups['water']
    extra={'inside':sea&~off,'unusual':sea&off,'vapour':sea&dev[:,1],
           'wet':sea&(x[:,1]>m['high'][i,1]),'drought':sea&(x[:,1]<m['low'][i,1])}
    groups.update(extra)
    del data,y
    kind=(x[:,7]==1.).astype(np.int8)
    kind[~(sea|groups['dry'])]=2
    checks={}
    for name,mask in groups.items():
        typical=evaluate(actual,pred,w,mask,ref)
        drop={}
        for k,result in r.items():
            est=result[i]
            common=mask&np.isfinite(est)
            drop[k]=dict(absent=int((mask&~common).sum()),
                comparable=evaluate(actual,pred,w,common,ref),noGroup=evaluate(actual,est,w,common,ref))
        checks[name]=dict(cases=int(mask.sum()),off=int((mask&off).sum()),standard=typical,removal=drop)
    info=dict(i=i,actual=actual,pred=pred,weights=w,kind=kind,off=off,sector=groups['sector'],coastal=groups['shore'])
    return info,dict(year=TRANSFER,context=archive,payload=content(info),groups=checks)


def run(out):
    t=law(out)
    m,seal=moments(out,t)
    r,omissions=recount(out,t,m)
    evidence,receipt=held(out,t,m,r,seal['constant']['peak'])
    save(str(out/'wind-removed.npz'),**r)
    save(str(out/'wind-2015.npz'),**evidence)
    return dict(version=VERSION,year=TRANSFER,controls=omissions,table=content(t),moments=content(m),omit=content(r),
        attributes=FEATURE_NAMES,holdout=receipt)


if __name__=='__main__':
    print(json.dumps(run(Path(sys.argv[1])),indent=1,allow_nan=False))
