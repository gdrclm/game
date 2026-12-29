"""Joint weather windows versus a permutation preserving every marginal quantile."""
import numpy as np
import sys,json
from hashlib import sha256
from pathlib import Path
from scipy.special import ndtr
from spell_library import library,group,pick,read,source,FEATURE_NAMES,WIDTH,LEVELS,E,content,VERSION
from weather_archive import PER,Q,SITES
from synoptic_cov import neighbors,centers
from wind_load import spatial
from wind_compare import interpolation

BLOCKS=PER*Q
SLOTS=BLOCKS*WIDTH


def innovations(seed,year,xyz):
    if (type(seed)!=int or seed<0 or seed>=2**32 or type(year)!=int):
        raise ValueError('incorrect stream')
    cfg=read(E/'synoptic-cov.json')
    weights=interpolation(xyz,cfg['scaleChord'])
    weights.sort_indices()
    # Canonical support accumulation independent of target order or subset.
    from synoptic_cov import centers
    grid,area=centers(SITES)
    for k in range(0,len(xyz),512):
        sl=slice(weights.indptr[k],weights.indptr[min(k+512,len(xyz))])
        row=np.repeat(np.arange(k,min(k+512,len(xyz))),np.diff(weights.indptr[k:k+513]))
        col=weights.indices[sl]
        delta=xyz[row]-grid[col]
        weights.data[sl]=np.exp(-2.*np.sum(delta*delta,axis=1)/cfg['scaleChord']**2)*np.sqrt(area[col])
    weights.data/=np.repeat(np.sqrt(np.add.reduceat(weights.data**2,weights.indptr[:-1])),np.diff(weights.indptr))
    assert np.isfinite(weights.data).all()
    def noise(k):
        tag=f'{seed}/macro.geography.weather/{VERSION}/{year}/{k}'
        key=int.from_bytes(sha256(tag.encode('ascii')).digest()[:16],'big')
        return np.random.Generator(np.random.Philox(key)).standard_normal(2*BLOCKS)
    modes=weights@np.stack([noise(k) for k in SITES])
    return ndtr(modes).reshape(-1,2)


def episode(v,ids,w,l):
    if not len(v):
        return None
    hits=v>=l
    denom=w.sum()
    def paired(a,b,weight=w):
        count=weight@(a.sum(1)+b.sum(1))
        return float(2*(weight@(a&b).sum(1))/count) if count else None
    def neighbor(axis):
        a,b=neighbors(ids,axis)
        return paired(hits[a],hits[b],np.sqrt(w[a]*w[b]))
    i,p=np.nonzero(hits&~np.pad(hits[:,:-1],((0,0),(1,0))))
    j,q=np.nonzero(hits&~np.pad(hits[:,1:],((0,0),(0,1))))
    assert np.array_equal(i,j) and np.all(q>=p)
    assert (q-p+1).sum()==hits.sum()
    all_=(p>0)&(q<SLOTS-1)
    starts=(p>0)
    g=w[i[all_]]
    h=6*(q-p+1)[all_]
    # Per-event maximum only across its own contiguous, strictly positive exceedances.
    values=v[hits]
    level=np.maximum.reduceat(values,np.r_[0,(q-p+1).cumsum()[:-1]])[all_] if len(i) else np.empty(0)
    def mean(data):
        return float(data@g/g.sum()) if len(g) else None
    join=np.arange(WIDTH,SLOTS,WIDTH)
    rest=np.setdiff1d(np.arange(1,SLOTS),join)
    return dict(cells=int(len(v)),n=int(hits.sum()),episodes=int(len(i)),whole=int(len(g)),
        duty=float(w@hits.sum(1)/(SLOTS*denom)),starts=float(w[i[starts]].sum()/denom),
        duration=mean(h),peak=mean(level),east=neighbor('east'),north=neighbor('north'),
        across=paired(hits[:,join-1],hits[:,join]),inside=paired(hits[:,rest-1],hits[:,rest]))


def compare(a,wind):
    d=a['dry']
    wet=d==0.
    coast=np.zeros_like(wet)
    coast[wet]=spatial(d.reshape(128,64),SITES[wet])
    pole=abs(centers(SITES)[0][:,2])>=np.sin(np.deg2rad(66.56))
    sector=SITES//64>=96
    zones=dict(water=wet,unseen=sector&wet,coast=coast,polar=wet&pole,mixed=(d>0)&(d<1.),land=d==1.)
    data=wind.reshape(len(d),SLOTS)
    result={}
    for tag,mask in zones.items():
        x=data[mask]
        area=a['area'][mask]
        result[tag]=[episode(x,SITES[mask],area,l) for l in LEVELS]
    return result


def intervention(t,bank,x,uv):
    sub=x[::73]
    rank=uv[::73]
    def get(q,k):
        return pick(bank,group(t,bank,q),*k.T)
    raw=get(sub,rank)
    assert np.array_equal(raw,get(sub[::-1],rank[::-1])[::-1])
    signals={}
    for j,label in enumerate(FEATURE_NAMES):
        if j==6:
            continue
        idx=np.roll(np.arange(len(sub)),len(sub)//2)
        current=sub.copy()
        columns=slice(5,7) if j==5 else j
        current[:,columns]=sub[idx,columns]
        z=get(current,rank)
        same=(current==sub).all(1)
        changed=(z!=raw).any(1)
        assert np.array_equal(raw[same],z[same])
        signals['season' if j==5 else label]=[int((~same).sum()),int(changed.sum())]
    assert np.array_equal(get(sub,rank),raw)
    return dict(n=len(sub),restored=True,signals=signals)


def test(out,t,bank,year):
    assert year in (2017,2015,2018,2021)
    a=source(out,year)
    x=a['x'].reshape(-1,len(FEATURE_NAMES))
    xy=centers(SITES)[0]
    seed=read(E/'wind3.json')['seed']
    rank=innovations(seed,year,xy)
    ids=SITES[::157][::-1]
    assert np.array_equal(rank.reshape(-1,BLOCKS,2)[ids].reshape(-1,2),innovations(seed,year,xy[ids]))
    groups=group(t,bank,x)
    severity=pick(bank,groups,rank[:,0])
    paired=pick(bank,groups,*rank.T)
    assert np.array_equal(pick(bank,groups[::-1],*rank[::-1].T)[::-1],paired)
    # Addresses and context stay fixed. Only the order of the selected 40 slots is broken.
    rng=np.random.Generator(np.random.Philox([seed,year,WIDTH]))
    scrambled=rng.permuted(paired,axis=1)
    assert np.array_equal(np.sort(scrambled,axis=1),np.sort(paired,axis=1))
    result=dict(year=year,seed=seed,source=content(a),innovations=content(dict(rank=rank)),
                controls=intervention(t,bank,x,rank),arms={})
    for tag,raw in [('observed',None),('severity',severity),('paired',paired),('unordered',scrambled)]:
        v=a['speed'] if raw is None else (raw.astype(float)+.5)/10
        result['arms'][tag]=compare(a,v)
        print(year,tag,[(round(h['starts'],3),round(h['duration'] or 0,1)) for h in result['arms'][tag]['water']],
              file=sys.stderr,flush=True)
    for k in result['arms']['paired']:
        for p,q in zip(result['arms']['paired'][k],result['arms']['unordered'][k],strict=True):
            assert p['duty']==q['duty']
    return result


if __name__=='__main__':
    out=Path(sys.argv[1])
    tree,bank=library(out)
    years=list(map(int,sys.argv[2:])) or [2017,2015,2018,2021]
    print(json.dumps([test(out,tree,bank,y) for y in years],indent=1,allow_nan=False))
