"""Defensible spatial averaging for the few leaves without any donor of the observed surface."""
from pathlib import Path
import numpy as np
import sys
import json
from wind_moments import E,read,content,source,split,TRAIN,law,moments,decode,pressures,evaluate,save,unpack
from wind_load import score

VERSION='lab-surface-support-1'
YEARS=(2015,2017)
SURFACES=('sea','bank')


def splits(t):
    counts=t['counts']
    tree=t['index']
    nodes=np.where(tree>=0)[0]
    rows=nodes[np.argsort(tree[nodes])]
    assert np.array_equal(tree[rows],np.arange(len(counts)))
    parents=np.full(len(tree),-1)
    for k in np.flatnonzero(tree<0):
        for name in ('left','right'):
            child=t[name][k]
            assert child>k and parents[child]==-1
            parents[child]=k
    assert (parents[1:]>=0).all() and parents[0]<0
    return rows,parents


def matched(t,h,x,y,w):
    leaf=decode(t,x)
    peak=pressures(y)['peak']
    assert np.array_equal(np.bincount(leaf),t['counts'])
    all_l,parents=splits(t)
    nr=len(parents)
    result={}
    counts={}
    for k,label in enumerate(SURFACES):
        w0=w*(x[:,7]==float(k))
        def aggregate(v):
            a=np.zeros(nr)
            a[all_l]=np.bincount(leaf,weights=v,minlength=len(all_l))
            for j in range(nr-1,0,-1):
                a[parents[j]]+=a[j]
            return a
        area=aggregate(w0)
        load=aggregate(w0*peak)
        n=aggregate((w0>0).astype(float))
        observed=n[all_l]>0
        assert np.array_equal(observed,h['marine' if k==0 else 'land']>0)
        if not observed.any():
            raise ValueError('no donors on surface')
        parent=np.full(len(all_l),-1)
        level=np.zeros_like(parent)
        for j,idx in enumerate(all_l):
            ancestor=idx
            while n[ancestor]<=n[idx]:
                ancestor=parents[ancestor]
                if ancestor<0:
                    raise ValueError('no out-of-leaf surface support')
                level[j]+=1
            parent[j]=ancestor
        # The offset estimate excludes every observation from the target leaf.
        reserve=(load[parent]-load[all_l])/(area[parent]-area[all_l])
        size=(n[parent]-n[all_l]).astype(int)
        assert np.isfinite(reserve).all() and np.all((reserve>=0)&(reserve<=1)) and (size>0).all()
        result[label]=np.where(observed,h['peak'],reserve)
        result[label+'Exclude']=reserve
        result[label+'Missing']=~observed
        result[label+'Ancestor']=parent
        result[label+'Size']=size
        result[label+'Levels']=level
        counts[label]=dict(missing=int((~observed).sum()),depth=int(level.max()),minimum=int(size.min()),
            low=float(result[label].min()),high=float(result[label].max()))
    return result,counts


def validation(out,t,h,other,year,ref):
    if year in TRAIN or year not in YEARS:
        raise ValueError('unknown year')
    data=source(out,year)
    x,y,w=split(data,0,128)
    actual=pressures(y)['peak']
    groups=decode(t,x)
    standard=h['peak'][groups]
    results={}
    for k,label in enumerate(SURFACES):
        mask=x[:,7]==k
        unavailable=mask&other[label+'Missing'][groups]
        def eval_(rule,sel):
            return evaluate(actual,rule,w,sel,ref)
        population=other[label+'Exclude'][groups]
        alt=other[label][groups]
        assert np.array_equal(alt[mask&~unavailable],standard[mask&~unavailable])
        records=[]
        for leaf in np.unique(groups[unavailable]):
            sel=unavailable&(groups==leaf)
            records.append(dict(leaf=int(leaf),blocks=int(sel.sum()),sites=int(sel.reshape(-1,36).any(1).sum()),
                            donors=int(other[label+'Size'][leaf]),levels=int(other[label+'Levels'][leaf]),
                            parent=float(population[sel][0]),standard=float(standard[sel][0]),
                            observed=float(np.average(actual[sel],weights=w[sel]))))
        ans=dict(count=int(mask.sum()),absent=int(unavailable.sum()),rows=records,full=eval_(standard,mask),
                 revised=eval_(alt,mask),omitLeaf=eval_(population,mask),absentMixed=eval_(standard,unavailable),
                 absentParent=eval_(alt,unavailable))
        results[label]=ans
        print(year,label,ans['absent'],records,ans['omitLeaf']['year'],file=sys.stderr,flush=True)
    return dict(year=year,hash=content(data),**results)


def receipt(out,t,h):
    r=read(E/'wind-parent.json')
    values=unpack(out/'wind-parent.npz')
    if not (r['version']==VERSION and r['law']==content(t) and r['moments']==content(h)
            and r['hash']==content(values)):
        raise ValueError('stale wind support')
    return values


def survey(out):
    t=law(out)
    h,seal=moments(out,t)
    inputs=[]
    for year,record in zip(TRAIN,read(E/'wind-law.json')['train'],strict=True):
        data=source(out,year)
        assert record['year']==year and record['hash']==content(data)
        inputs.append(split(data,0,96))
        del data
    values,counts=matched(t,h,*[np.concatenate(col) for col in zip(*inputs,strict=True)])
    del inputs
    tests=[validation(out,t,h,values,year,seal['constant']['peak']) for year in YEARS]
    save(str(out/'wind-parent.npz'),**values)
    return dict(version=VERSION,law=content(t),moments=content(h),hash=content(values),
                training=list(TRAIN),counts=counts,years=tests)


if __name__=='__main__':
    print(json.dumps(survey(Path(sys.argv[1])),indent=1,allow_nan=False))
