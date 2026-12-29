"""Weighted conditional distribution of whole ordered 10-day wind records at W4 resolution."""
import sys,json
from pathlib import Path
import numpy as np
from wind_parent import splits,receipt,law,moments,read,source,decode,TRAIN,E,content,split,save,unpack
from blocks import WIDTH,LEVELS
from weather_archive import FEATURE_NAMES

VERSION='lab-block-order-1'



def cumulative_mass(weight):
    # The largest ancestor has >200k entries. Keep the final endpoint
    # from inheriting the summation error of the preceding distribution.
    cumulative=np.empty_like(weight,dtype=np.float64)
    total=debt=0.
    for j,value in enumerate(weight):
        change=float(value)-debt
        updated=total+change
        debt=(updated-total)-change
        cumulative[j]=total=updated
    assert total>0 and (weight>0).all()
    return cumulative/total


def build(root):
    t=law(root)
    summary,stamp=moments(root,t)
    matched=receipt(root,t,summary)
    train=read(E/'wind-law.json')['train']
    inputs=[]
    for year,record in zip(TRAIN,train,strict=True):
        data=source(root,year)
        assert record['year']==year and record['hash']==content(data)
        inputs.append(split(data,0,96))
        del data
    x,y,w=[np.concatenate(col) for col in zip(*inputs,strict=True)]
    del inputs
    leaf=decode(t,x)
    assert np.array_equal(np.bincount(leaf),t['counts'])
    rows,parents=splits(t)
    groups=np.arange(len(rows))
    support=np.stack([groups,groups])
    regions=[]
    for j in groups:
        regions.append(np.flatnonzero(leaf==j))
    # Same precedent as the physical load owner: a group with no example of
    # the actual surface uses its first supported ancestor, restricted to that surface.
    buckets={}
    for tag,k in (('sea',0),('bank',1)):
        for j in np.flatnonzero(matched[tag+'Missing']):
            node=matched[tag+'Ancestor'][j]
            if (k,node) in buckets:
                support[k,j]=buckets[k,node]
                assert len(regions[support[k,j]])==matched[tag+"Size"][j]
                continue
            buckets[k,node]=len(regions)
            path=np.zeros(len(parents),bool)
            path[node]=True
            for i in range(1,len(path)):
                path[i]|=path[parents[i]]
            ok=np.flatnonzero(path[rows][leaf]&(x[:,7]==k))
            assert len(ok)==matched[tag+'Size'][j] and len(ok)>0
            assert np.all(leaf[ok]!=j)
            support[k,j]=len(regions)
            regions.append(ok)
    quantity=np.floor(10*y).astype(np.uint16)
    recovered=(quantity.astype(float)+.5)/10
    assert np.max(np.abs(recovered-y))<=.05000000001
    for u in LEVELS:
        assert np.array_equal(recovered>=u,y>=u)
    # Within a group donor indices, longitude and year must never enter the ordering.
    phase=np.argmax(quantity,axis=1)
    peak=np.max(quantity,axis=1)
    keys=[quantity[:,i] for i in range(WIDTH-1,-1,-1)]+[w,peak]
    rank=np.empty(len(w),np.int64)
    rank[np.lexsort(keys)]=np.arange(len(w))
    order=[]
    offset=[0]
    levels=[]
    cdf=[]
    regular=[]
    zero=[]
    for j,item in enumerate(regions):
        idx=item[np.argsort(rank[item])]
        weight=w[idx]
        assert np.all(weight>0)
        cumulative=cumulative_mass(weight)
        cumulative[-1]=1.
        regular.append(cumulative)
        # Split the probability mass into about sqrt(n) bands by count.
        # Exact inclusion probabilities retain the original area weights.
        parts=np.array_split(idx,int(np.ceil(np.sqrt(len(idx)))))
        scale=[]
        mass=weight.sum()
        for block in parts:
            a=block[np.lexsort((rank[block],phase[block]))]
            q=cumulative_mass(w[a])
            q[-1]=1.
            order.append(a)
            cdf.append(q)
            p=w[a].sum()/mass
            scale.append(p)
            levels.append(len(a))
            assert np.allclose(np.diff(np.r_[0,q])*p,w[a]/mass,rtol=1.e-11,atol=1.e-14)
        zero.append(idx)
        assert np.isclose(sum(scale),1.)
        offset.append(len(order))
    ids=np.concatenate(order)
    bound=np.r_[0,np.cumsum(levels)]
    band=np.asarray(offset)
    raw=np.concatenate(zero)
    # Only probability weights and velocities survive. No terrestrial coordinates or dates.
    bank=dict(group=band,support=support,cut=bound,phaseCDF=np.concatenate(cdf),rankCDF=np.concatenate(regular),
              ordered=quantity[ids],ranked=quantity[raw])
    assert len(ids)==len(raw)==bound[-1] and band[-1]==len(levels)
    save(str(root/'spell-library.npz'),**bank)
    assert content(unpack(root/'spell-library.npz'))==content(bank)
    return dict(version=VERSION,archive=train,parent=content(matched),law=content(t),summary=stamp['hash'],
        source=len(leaf),donor=len(ids),uniqueGroups=len(rows),extra=len(regions)-len(rows),width=WIDTH,
        hash=content(bank),bands=len(levels),low=min(levels),high=max(levels))


def library(root):
    meta=read(E/'spell-library.json')
    t=law(root)
    tab=unpack(root/'spell-library.npz')
    if (meta['version']!=VERSION or meta['width']!=WIDTH or meta['law']!=content(t)
            or meta['hash']!=content(tab) or meta['parent']!=read(E/'wind-parent.json')['hash']
            or meta['archive']!=read(E/'wind-law.json')['train']):
        raise ValueError('foreign distribution')
    return t,tab


def group(t,bank,x):
    leaf=decode(t,x)
    g=leaf.copy()
    for j in (0,1):
        m=x[:,7]==j
        g[m]=bank['support'][j,leaf[m]]
    return g


def pick(bank,groups,rank,phase=None):
    n=len(groups)
    if (groups.ndim!=1 or groups.dtype.kind not in 'iu' or not n or groups.min()<0
            or int(groups.max())+1>=len(bank["group"])):
        raise ValueError('unknown conditions')
    for u in ([rank,phase] if phase is not None else [rank]):
        if u.shape!=(n,) or not np.isfinite(u).all() or u.min()<0 or u.max()>1:
            raise ValueError('invalid rank')
    def order(z):
        sort=np.argsort(z,kind='stable')
        ia,start=np.unique(z[sort],return_index=True)
        for j,l,h in zip(ia,start,[*start[1:],n],strict=True):
            yield j,sort[l:h]
    location=np.full(n,-1,dtype=np.int64)
    for g,b in order(groups):
        l,h=bank['cut'][bank['group'][g:g+2]]
        location[b]=l+np.searchsorted(bank['rankCDF'][l:h],rank[b])
        assert (location[b]<h).all()
    if phase is None:
        return bank['ranked'][location]
    tier=np.searchsorted(bank['cut'],location,side='right')-1
    for k,b in order(tier):
        l,h=bank['cut'][k:k+2]
        location[b]=l+np.searchsorted(bank['phaseCDF'][l:h],phase[b])
        assert (location[b]<h).all()
    return bank['ordered'][location]


if __name__=='__main__':
    print(json.dumps(build(Path(sys.argv[1])),indent=1,allow_nan=False))
