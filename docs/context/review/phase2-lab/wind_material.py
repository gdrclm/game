"""Conditional event law fitted to measurements on each material; never a map of locations."""
import sys,json
import numpy as np
from pathlib import Path
from wind_memory import material,source,split,TRAIN,KINDS,E,read,content,decode,rank_law,scores,memory,ANNUAL,save,unpack
from wind_law import LEVELS,WIDTH,draw,FEATURE_NAMES

VERSION='lab-surface-wind-1'


def decode_material(t,x):
    if x.ndim!=2 or x.shape[1]!=len(FEATURE_NAMES) or not np.isfinite(x).all() or not len(x):
        raise ValueError('bad input for surface law')
    if x[:,7].min()<0 or x[:,7].max()>1:
        raise ValueError('invalid surface')
    surf=material(x)
    hit=np.full(len(x),-1,dtype=np.int32)
    for k,name in enumerate(KINDS):
        ok=surf==k
        if not ok.any():
            continue
        tree={m:t[name+m] for m in ['index','feature','threshold','left','right']}
        hit[ok]=decode(tree,x[ok])
    assert (hit>=0).all() and np.array_equal(t['surface'][hit],surf)
    return hit,surf


def fit(root,*,transform=None,filename='wind-material.npz',version=VERSION):
    if (transform is None)!=(version==VERSION) or (transform is None)!=(filename=='wind-material.npz'):
        raise ValueError('version the alternative separately')
    import sklearn
    from sklearn.tree import DecisionTreeRegressor
    baseline=read(E/'wind-law.json')
    assert sklearn.__version__==baseline['sklearn']
    rows=[]
    for year,stamp in zip(TRAIN,baseline['train'],strict=True):
        a=source(root,year)
        assert content(a)==stamp['hash'] and year==stamp['year']
        if transform is not None:
            x=transform(a['x'])
            assert x.shape==a['x'].shape and np.isfinite(x).all()
            assert np.array_equal(x[...,:2],a['x'][...,:2]) and np.array_equal(x[...,4:],a['x'][...,4:])
            a['x']=x
        rows.append(split(a,0,96))
        del a
    x,y,w=[np.concatenate(v) for v in zip(*rows,strict=True)]
    del rows
    bins=np.floor(10*y).astype(np.int32)
    limit=baseline['bins']
    assert bins.max()+1==limit and bins.min()==0
    for level in LEVELS:
        assert np.array_equal(y>=level,bins>=level*10.)
    blocks=material(x)
    t={}
    joint=[]
    kinds=[]
    count=[]
    lags=[]
    bands=[]
    notes={}
    stored=np.full(len(x),-1,dtype=np.int32)
    for k,label in enumerate(KINDS):
        sourceRows=np.flatnonzero(blocks==k)
        n=len(sourceRows)
        assert n%ANNUAL==0
        # The same rule as W4. No knowledge of the evaluation sector, calendar or event count.
        few=int(np.ceil(np.sqrt(n)))
        tree=DecisionTreeRegressor(criterion='squared_error',min_samples_leaf=few,random_state=0)
        tree.fit(x[sourceRows],np.sort(y[sourceRows],axis=1),sample_weight=w[sourceRows])
        nodes,group,nRows=np.unique(tree.apply(x[sourceRows]),return_inverse=True,return_counts=True)
        assert nRows.min()>=few
        child=tree.tree_
        ix=np.full(child.node_count,-1,dtype=np.int32)
        ix[nodes]=len(joint)+np.arange(len(nodes))
        stored[sourceRows]=ix[nodes[group]]
        for field,data in [('index',ix),('feature',child.feature.astype(np.int16)),('threshold',child.threshold),
                ('left',child.children_left.astype(np.int32)),('right',child.children_right.astype(np.int32))]:
            t[label+field]=data
        order=sourceRows[np.argsort(group,kind='stable')]
        off=np.r_[0,nRows.cumsum()]
        for j,cnt in enumerate(nRows):
            sample=order[off[j]:off[j+1]]
            assert len(sample)==cnt and (blocks[sample]==k).all()
            table,coef=rank_law(bins[sample],w[sample],limit)
            joint.append(table)
            lags.append(coef)
            kinds.append(k)
            count.append(cnt)
            bands.append(np.stack([x[sample].min(0),x[sample].max(0)]))
        notes[label]=dict(n=n,min=few,smallest=int(nRows.min()),largest=int(nRows.max()),groups=len(nRows),
            depth=int(child.max_depth),splits=np.bincount(child.feature[child.feature>=0],minlength=len(FEATURE_NAMES)).tolist())
    t.update(surface=np.array(kinds),cdf=np.stack(joint),rho=np.array(lags),count=np.asarray(count),bands=np.stack(bands))
    label,dry=decode_material(t,x)
    assert np.array_equal(stored,label)
    z=scores(t['cdf'])[label[:,None],bins]
    assert np.isfinite(z).all()
    join=[]
    for k,name in enumerate(KINDS):
        s=dry==k
        assert np.all(s.reshape(-1,ANNUAL)==s[::ANNUAL,None])
        left=z[s,-1].reshape(-1,ANNUAL)[:,:-1]
        right=z[s,0].reshape(-1,ANNUAL)[:,1:]
        value=memory(left,right,w[s][::ANNUAL])
        join.append(value)
        notes[name].update(inside=float(np.average(t['rho'][label[s]],weights=w[s])),across=value)
    t['across']=np.array(join)
    save(str(root/filename),**t)
    assert content(t)==content(unpack(root/filename))
    return dict(version=version,sklearn=sklearn.__version__,features=FEATURE_NAMES,train=baseline['train'],
        n=len(x),groups=len(count),observations=notes,hash=content(t))


def get(root):
    t=unpack(root/'wind-material.npz')
    receipt=read(E/'wind-material.json')
    if not (receipt['train']==read(E/'wind-law.json')['train'] and receipt['version']==VERSION
         and receipt['features']==list(FEATURE_NAMES) and receipt['hash']==content(t)):
        raise ValueError('unverified weather law')
    return t


if __name__=='__main__':
    print(json.dumps(fit(Path(sys.argv[1])),indent=1,allow_nan=False))
