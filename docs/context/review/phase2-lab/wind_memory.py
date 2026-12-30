"""Separate conditional surface support and rank memory. Training contains no evaluation years."""
import numpy as np
from pathlib import Path
from scipy.special import ndtri
import json,sys
from wind_parent import splits,source,split,TRAIN,E,read,content,decode,law,save,unpack
from wind_law import draw
from weather_archive import Q,PER,WIDTH,FEATURE_NAMES

VERSION='lab-rank-memory-1'
ANNUAL=Q*PER
KINDS=('water','mixed','land')
METHODS=('all','present','sufficient')


def material(x):
    d=x[:,7]
    assert np.isfinite(d).all() and (d>=0).all() and (d<=1).all()
    return np.where(d==0.,0,np.where(d==1.,2,1))


def rank_law(raw,weights,bins):
    w=weights[:,None]
    count=np.bincount(raw.ravel(),np.broadcast_to(w,raw.shape).ravel(),minlength=bins)
    cum=np.cumsum(count)
    assert np.isclose(cum[-1],weights.sum()*WIDTH,rtol=1.e-11,atol=0.)
    cdf=cum/cum[-1]
    normal=scores(cdf)
    z=normal[raw]
    rho=memory(z[:,:-1],z[:,1:],weights)
    return cdf,rho


def memory(a,b,w):
    assert a.shape==b.shape and a.ndim==2 and len(a)==len(w)>0
    assert np.isfinite(a).all() and np.isfinite(b).all() and np.min(w)>0
    def total(v):
        return w@v.mean(1)/w.sum()
    a=a-total(a)
    b=b-total(b)
    rho=total(a*b)/np.sqrt(total(a*a)*total(b*b))
    if not np.isfinite(rho) or abs(rho)>=1:
        raise ValueError('unsupported wind memory')
    return float(rho)


def scores(cdf):
    edge=np.diff(cdf,axis=-1,prepend=0.)
    assert (edge>=0).all() and np.all(cdf[..., -1]==1.)
    # Empty bins are deliberately unusable.
    return ndtri(np.where(edge>0,cdf-.5*edge,np.nan))


def pooled(t,x,speed,w,minimum):
    bins=t['cdf'].shape[1]
    atoms=np.floor(speed*10.).astype(np.int32)
    assert atoms.min()>=0 and atoms.max()<bins
    node,parent=splits(t)
    leaf=decode(t,x)
    assert np.array_equal(np.bincount(leaf),t['counts'])
    land=material(x)
    n=len(leaf)
    rows=len(node)
    k=len(parent)
    address=np.empty((len(METHODS),len(KINDS),rows),np.int32)
    dist=np.zeros_like(address)
    groups={}
    distributions=[]
    rho=[]
    support=[]
    for mask in (-1,0,1,2):
        members=(np.ones(n,bool) if mask<0 else land==mask)
        count=np.zeros(k,np.int64)
        count[node]=np.bincount(leaf[members],minlength=rows)
        for j in range(k-1,0,-1):
            count[parent[j]]+=count[j]
        assert count[0]==members.sum() and count[0]>=minimum
        # The split tree is depth first. This interval covers precisely all descendant leaves.
        first=np.full(k,rows)
        last=np.full(k,-1)
        first[node]=last[node]=np.arange(rows)
        for j in range(k-1,0,-1):
            p=parent[j]
            first[p]=min(first[p],first[j])
            last[p]=max(last[p],last[j])
        avail=np.flatnonzero(members)
        order=avail[np.argsort(leaf[avail],kind='stable')]
        off=np.searchsorted(leaf[order],np.arange(rows+1))
        for mode,threshold in enumerate((0,1,minimum)):
            if (mask<0)!=(mode==0):
                continue
            for b,start in enumerate(node):
                j=start
                depth=0
                while count[j]<threshold:
                    j=parent[j]
                    if j==-1:
                        raise ValueError('no measured support')
                    depth+=1
                key=(mask,j)
                if key not in groups:
                    idx=order[off[first[j]]:off[last[j]+1]]
                    assert len(idx)==count[j]
                    if mask>=0:assert np.all(land[idx]==mask)
                    row,lag=rank_law(atoms[idx],w[idx],bins)
                    if mask<0:assert np.allclose(row,t['cdf'][b],rtol=0,atol=2.e-12)
                    groups[key]=len(distributions)
                    distributions.append(row if mask>=0 else t['cdf'][b])
                    rho.append(lag)
                    support.append(len(idx))
                current=slice(None) if mask<0 else mask
                address[mode,current,b]=groups[key]
                dist[mode,current,b]=depth
    table=dict(cdf=np.stack(distributions),rho=np.array(rho),count=np.array(support),lookup=address,depth=dist)
    assert np.min(table['count'][address[-1]])>=minimum
    join=np.empty((len(METHODS),len(KINDS)))
    notes={}
    for m,method in enumerate(METHODS):
        row=address[m,land,leaf]
        z=scores(table['cdf'])[row[:,None],atoms]
        assert np.isfinite(z).all()
        shape=(-1,ANNUAL)
        y=land.reshape(shape)
        assert np.all(y==y[:,0:1])
        notes[method]={}
        for j,key in enumerate(KINDS):
            h=y[:,0]==j
            left=z[:,-1].reshape(shape)[h,:-1]
            right=z[:,0].reshape(shape)[h,1:]
            join[m,j]=memory(left,right,w.reshape(shape)[h,0])
            group=np.where(land==j)[0]
            ix=row[group]
            lags=table['rho'][ix]
            steps=dist[m,j,leaf[group]]
            notes[method][key]=dict(mean=float(np.average(lags,weights=w[group])),cross=float(join[m,j]),
                train=int(len(group)),lift=int(np.sum(steps>0)),highest=int(steps.max()),
                minDonors=int(table['count'][ix].min()),n=int(len(np.unique(ix))))
    table['across']=join
    return table,notes


def fit(root):
    t=law(root)
    base=read(E/'wind-law.json')
    inputs=[]
    for year,stamp in zip(TRAIN,base['train'],strict=True):
        a=source(root,year)
        assert year==stamp['year'] and content(a)==stamp['hash']
        inputs.append(split(a,0,96))
        del a
    x,speed,w=[np.concatenate(v) for v in zip(*inputs,strict=True)]
    del inputs
    assert len(x)==base['rows'] and np.isclose(base['minimum'],np.ceil(np.sqrt(len(x))))
    table,notes=pooled(t,x,speed,w,base['minimum'])
    save(str(root/'wind-memory.npz'),**table)
    assert content(table)==content(unpack(root/'wind-memory.npz'))
    return dict(version=VERSION,training=base['train'],law=content(t),summary=notes,groups=len(table['count']),
        minRho=float(table['rho'].min()),maxRho=float(table['rho'].max()),hash=content(table))


def retrieve(root):
    table=unpack(root/'wind-memory.npz')
    t=law(root)
    stamp=read(E/'wind-memory.json')
    if not (stamp['law']==content(t) and stamp['version']==VERSION and stamp['hash']==content(table)
            and stamp['training']==read(E/'wind-law.json')['train']):
        raise ValueError('foreign memory')
    return t,table


if __name__=='__main__':
    print(json.dumps(fit(Path(sys.argv[1])),indent=1,allow_nan=False))
