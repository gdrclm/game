"""Conditional distribution of 6-hourly marine wind speed. Transfer no site or time series."""
from pathlib import Path
import sys
import json
import numpy as np
from ledger5 import content
from simulation import save
from weather_archive import FEATURE_NAMES,source,split,TRAIN,E
from blocks import LEVELS,WIDTH
from proof4 import read,unpack

VERSION='conditional-wind-law-1'
FORMAT='quantile-rows-decimetre-1'


def decode(table,x):
    if (x.ndim!=2 or x.shape[1]!=len(FEATURE_NAMES) or not np.isfinite(x).all()
        or np.any(x[:,0]<=0) or np.any(x[:,2]<=0) or np.any(x[:,1]<0) or np.any(x[:,3]<0)
        or np.any(abs(x[:,4:7])>1.) or np.any((x[:,7:]<0)|(x[:,7:]>1))
        or not np.allclose((x[:,5:7]**2).sum(1),1.,atol=1.e-12,rtol=0.)):
        raise ValueError('missing or invalid physical background')
    xi=x.astype(np.float32)
    rows=table['index']
    current=np.zeros(len(x),np.int32)
    for k in range(len(rows)):
        a=np.flatnonzero(rows[current]<0)
        if not len(a):
            break
        ids=current[a]
        left=xi[a,table['feature'][ids]]<=table['threshold'][ids]
        current[a]=np.where(left,table['left'][ids],table['right'][ids])
    else:
        raise ValueError('cyclic source')
    return rows[current]


def draw(table,leaf,ranks):
    if (ranks.ndim!=2 or ranks.shape!=(len(leaf),WIDTH) or not np.isfinite(ranks).all()
        or np.any((ranks<0)|(ranks>1)) or leaf.dtype.kind not in 'iu' or
        np.any(leaf<0) or np.any(leaf>=len(table['cdf']))):
        raise ValueError('invalid observer or ranks')
    order=np.argsort(leaf,kind='stable')
    result=np.empty_like(ranks,dtype=np.float64)
    keys,begin=np.unique(leaf[order],return_index=True)
    for q,start,stop in zip(keys,begin,[*begin[1:],len(leaf)],strict=True):
        i=order[start:stop]
        cdf=table['cdf'][q]
        # Use the first *occupied* bin also for a rank of zero.
        u=np.maximum(ranks[i],np.nextafter(0.,1.))
        result[i]=(.5+np.searchsorted(cdf,u,side='left'))*.1
    return result


def law(root):
    m=read(E/'wind-law.json')
    data=unpack(root/'wind-law.npz')
    if not (m['version']==VERSION and m['format']==FORMAT and m['features']==list(FEATURE_NAMES)
        and m['hash']==content(data)):
        raise ValueError('missing or changed wind law')
    return data


def fit(root):
    import sklearn
    from sklearn.tree import DecisionTreeRegressor
    support=[]
    rows=[]
    for year in TRAIN:
        a=source(root,year)
        support.append(dict(year=year,hash=content(a)))
        rows.append(split(a,0,96))
        del a
    x,speed,w=[np.concatenate(t) for t in zip(*rows,strict=True)]
    del rows
    n=len(x)
    minimum=int(np.ceil(np.sqrt(n)))
    assert np.isfinite(x).all() and (w>0).all() and (speed>=0).all()
    # Coarse background only. No longitude, site number, seed, output date or raster label.
    model=DecisionTreeRegressor(criterion='squared_error',min_samples_leaf=minimum,random_state=0)
    model.fit(x,np.sort(speed,axis=1),sample_weight=w)
    tree=model.tree_
    raw=model.apply(x)
    keys,index,count=np.unique(raw,return_inverse=True,return_counts=True)
    assert count.min()>=minimum
    ranks=np.full(tree.node_count,-1,dtype=np.int32)
    ranks[keys]=np.arange(len(keys))
    table=dict(index=ranks,feature=tree.feature.astype(np.int16),threshold=tree.threshold,
               left=tree.children_left.astype(np.int32),right=tree.children_right.astype(np.int32),counts=count)
    assert np.array_equal(decode(table,x),index)
    bins=np.floor(speed*10.).astype(np.int32)
    approximate=(bins+.5)*.1
    errors=float(np.max(abs(speed-approximate)))
    assert errors<=.05+1.e-13
    for level in LEVELS:
        assert np.array_equal(speed>=level,approximate>=level)
    def norm(a):
        return np.minimum(1.,(a/LEVELS[1])**2)
    diff=float(np.max(abs(norm(approximate)-norm(speed))))
    assert diff<=.1/LEVELS[1]
    del approximate
    width=int(bins.max()+1)
    frequencies=np.zeros((len(keys),width))
    for j in range(WIDTH):
        frequencies+=np.bincount(index*width+bins[:,j],w,minlength=width*len(keys)).reshape(-1,width)
    totals=np.bincount(index,w)*WIDTH
    assert np.allclose(frequencies.sum(1),totals,rtol=1.e-12,atol=0.)
    cdf=np.cumsum(frequencies,axis=1)
    table.update(cdf=cdf/cdf[:,[-1]],low=x.min(0),high=x.max(0))
    assert np.all(np.diff(table['cdf'],axis=1)>=0)
    assert np.all(table['cdf'][:,-1]==1.)
    save(str(root/'wind-law.npz'),**table)
    rank=np.linspace(0,1,WIDTH)[None,:].repeat(len(keys),axis=0)
    whole=draw(table,np.arange(len(keys)),rank)
    assert np.all(np.diff(whole,axis=1)>=0) and np.isfinite(whole).all()
    negative=0
    for bad in [(0,0.),(1,-1.),(2,0.),(3,-1.),(4,-2.),(7,1.1),(8,np.nan)]:
        u=x[:1].copy()
        u[0,bad[0]]=bad[1]
        try:
            decode(table,u)
        except ValueError:
            negative+=1
        else:
            raise AssertionError('unsupported wind law')
    importance=np.bincount(tree.feature[tree.feature>=0],minlength=x.shape[1])
    return dict(version=VERSION,format=FORMAT,features=FEATURE_NAMES,train=support,rows=n,
                sklearn=sklearn.__version__,minimum=minimum,leaves=len(keys),treeDepth=model.get_depth(),
                population=[int(count.min()),int(count.max())],splits=importance.tolist(),negative=negative,
                bins=width,speedError=errors,pressureError=diff,hash=content(table),
                low=table['low'].tolist(),high=table['high'].tolist())


if __name__=='__main__':
    print(json.dumps(fit(Path(sys.argv[1])),indent=1,allow_nan=False))
