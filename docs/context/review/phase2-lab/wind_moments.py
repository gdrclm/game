"""Separate climatic risk from one realization. Retain the joint observed block distributions."""
from pathlib import Path
import numpy as np
import sys
import json
from weather_archive import E,TRAIN,split,source,SITES,FEATURE_NAMES,content,read
from wind_law import law,decode,unpack,save
from blocks import PER,Q
from wind_load import pressures,evaluate,spatial


VERSION='wind-block-moments-1'


def aggregate(a,i,w,sites):
    return np.bincount(i,a*w,minlength=sites)


def calibrate(out,table):
    source_ids=read(E/'wind-law.json')['train']
    parts=[]
    for year,record in zip(TRAIN,source_ids,strict=True):
        a=source(out,year)
        assert content(a)==record['hash'] and record['year']==year
        parts.append(split(a,0,96))
        del a
    x,speed,w=[np.concatenate(t) for t in zip(*parts,strict=True)]
    del parts
    h=pressures(speed)
    del speed
    leaf=decode(table,x)
    assert np.array_equal(np.bincount(leaf),table['counts'])
    n=len(table['counts'])
    mass=aggregate(np.ones_like(w),leaf,w,n)
    values={k:aggregate(v,leaf,w,n)/mass for k,v in h.items()}
    sd=np.sqrt(aggregate((h['peak']-values['peak'][leaf])**2,leaf,w,n)/mass)
    assert (values['peak']>=values['mean']).all() and (values['gale']>=values['storm']).all()
    assert np.isfinite(sd).all() and (sd>0).all()
    const={k:float(np.average(v,weights=w)) for k,v in h.items()}
    low=np.full((n,x.shape[1]),np.inf)
    high=-low.copy()
    np.minimum.at(low,leaf,x)
    np.maximum.at(high,leaf,x)
    assert np.array_equal(low.min(0),table['low']) and np.array_equal(high.max(0),table['high'])
    table_out=dict(**values,sd=sd,low=low,high=high,weight=mass,
        marine=aggregate((x[:,7]==0.).astype(float),leaf,w,n)/mass,
        land=aggregate((x[:,7]==1.).astype(float),leaf,w,n)/mass)
    edges=dict(dry=(1,.01),humid=(1,.99),south=(4,.01),north=(4,.99))
    stress={}
    for k,(column,q) in edges.items():
        limit=float(np.quantile(x[:,column],q))
        mask=x[:,column]<=limit if q<.5 else x[:,column]>=limit
        weight=aggregate((~mask).astype(float),leaf,w,n)
        reserve=aggregate((~mask)*h['peak'],leaf,w,n)
        reduced=np.divide(reserve,weight,out=np.full_like(weight,np.nan),where=weight>0)
        table_out[k]=np.where(weight>0,reduced,-1.)
        stress[k]=dict(column=column,limit=limit,below=q<.5,excluded=int(mask.sum()),
                       empty=int((weight==0.).sum()))
    result=dict(version=VERSION,law=content(table),hash=content(table_out),source=source_ids,
                constant=const,edges=stress,leaves=n,neverSea=int((table_out['marine']==0).sum()),
                neverLand=int((table_out['land']==0).sum()))
    save(str(out/'wind-moments.npz'),**table_out)
    return result


def moments(out,table):
    seal=read(E/'wind-moments.json')
    m=unpack(out/'wind-moments.npz')
    if not (seal['version']==VERSION and seal['hash']==content(m) and seal['law']==content(table)):
        raise ValueError('unbound wind moments')
    return m,seal


def validation(out,table,year):
    if year in TRAIN:
        raise ValueError('training year')
    data=source(out,year)
    m,seal=moments(out,table)
    x,speed,w=split(data,0,128)
    i=decode(table,x)
    obs=pressures(speed)
    pred=m['peak'][i]
    d=data['dry']
    sea=d==0.
    land=d==1.
    mixed=~(land|sea)
    coast=np.zeros_like(sea)
    coast[sea]=spatial(d.reshape(128,64),SITES[sea])
    a=SITES//64<96
    def rep(v):
        return np.repeat(v,Q*PER)
    def score(sub,y=pred):
        assert np.all((0<=y[sub])&(y[sub]<=1))
        return evaluate(obs['peak'],y,w,sub,seal['constant']['peak'])
    groups=dict(sea=sea,time=sea&a,sector=sea&~a,mixed=mixed,coast=coast,
                  land=land,landSector=land&~a,mixedSector=mixed&~a)
    scores={k:score(rep(v)) for k,v in groups.items()}
    tails={}
    for k,r in seal['edges'].items():
        v=x[:,r['column']]
        mask=v<=r['limit'] if r['below'] else v>=r['limit']
        valid=mask&(m[k][i]>=0)
        tails[k]=dict(complete=score(mask),withoutTrainingTail=score(valid,m[k][i]),
            unsupported=int((mask&~valid).sum()),sea=score(mask&rep(sea)))
    far=(x<m['low'][i])|(x>m['high'][i])
    outside=((x<table['low'])|(x>table['high']))
    return dict(year=year,hash=content(data),law=seal['law'],source=seal['hash'],
        sectors=scores,tails=tails,outsideLeafByAxis=far.sum(0).tolist(),out=outside.sum(0).tolist(),
        withinLeaf=score(~far.any(1)),outsideLeaf=score(far.any(1)),outsideLibrary=score(outside.any(1)),
        noMarine=int((rep(sea)&(m['marine'][i]==0)).sum()),
        noLand=int((rep(land)&(m['land'][i]==0)).sum()))


if __name__=='__main__':
    root=Path(sys.argv[1])
    table=law(root)
    if len(sys.argv)==2:
        output=calibrate(root,table)
    else:
        output=[validation(root,table,int(s)) for s in sys.argv[2:]]
    print(json.dumps(output,indent=1,allow_nan=False))
