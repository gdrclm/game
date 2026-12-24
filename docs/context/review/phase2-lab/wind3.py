"""Conditional rank experiment on open-ocean ERA5. No field reconstruction or shipping assumption."""
from pathlib import Path
import numpy as np
import sys
import json
from hashlib import sha256
from synoptic_cov import VERSION,signals,neighbors,centers
from wind2 import training,load,weighted,measurement,NAMES
from blocks import samples,LEVELS,PER,WIDTH,Q

E=Path(__file__).parent/'evidence'
CASES=('independent','space','time','both')


def quantiles(h,x,u):
    if (u.ndim!=3 or u.shape[0]!=len(x) or np.any((u<0)|(u>1)) or not np.isfinite(u).all()):
        raise ValueError('invalid ranks')
    n=len(x)
    out=np.empty(u.shape,dtype=np.float64)
    for begin in range(0,n,128):
        b=slice(begin,begin+128)
        _,k=h.distance(x[b],h.k)
        speed=h.data['speed'][k].reshape(len(k),-1)
        order=np.argsort(speed,axis=1)
        H=h.w[k]
        area=np.take_along_axis(H,order//WIDTH,axis=1)
        cdf=area.cumsum(1)
        for j in range(len(k)):
            pos=np.searchsorted(cdf[j],u[begin+j]*cdf[j,-1],side='left')
            out[begin+j]=speed[j,order[j,pos]]
        if begin%25600==0:
            print(begin,n,file=sys.stderr,flush=True)
    return out


def draw(root,year,seed):
    h=training(root)
    base=load(root,[year])
    assert year not in h.data['year']
    s=np.unique(base['site'])
    assert np.array_equal(base['site'],np.repeat(s,PER*Q))
    cfg=json.loads((E/'synoptic-cov.json').read_text())
    latent=signals(cfg,seed,year,s,WIDTH*PER*Q)
    ranks=np.stack([latent[k].reshape(-1,WIDTH) for k in CASES],axis=1)
    del latent
    x=base['x']
    inside=((x>=h.low)&(x<=h.high)).all(1)
    # Isolate only the role of the joint rank. Hold distributions identical across all arms.
    subset=np.flatnonzero(inside)[::503]
    verify=quantiles(h,x[subset],ranks[subset])
    # Deliberately use a different traversal order in the verification.
    result=quantiles(h,x,ranks)
    assert np.array_equal(result[subset],verify)
    assert np.isfinite(result).all() and (result>=0).all()
    np.savez(root/f'joint-{year}.npz',wind=result,inside=inside,seed=seed,ids=s,year=year,
             version=np.array(VERSION),restored=len(subset))


def common(x,y,w):
    active=np.sum(x,axis=1)+np.sum(y,axis=1)
    co=np.sum(x&y,axis=1)
    value=w@active
    return dict(n=len(active),joint=int(co.sum()),active=int(active.sum()),fraction=float(2*(w@co)/value) if value else None)


def measure(v,sites,mask):
    rows=v.reshape(-1,WIDTH)
    weights=centers(sites)[1]
    per=np.repeat(weights,PER*Q)[mask.ravel()]
    pairs={}
    for axis in ('east','north'):
        for lag in (1,2,4):
            a,b=neighbors(sites,axis,lag)
            i,j=np.where(mask[a]&mask[b])
            x,y=a[i],b[i]
            pairs[axis+str(lag)]=(x,y,j,np.sqrt(weights[x]*weights[y]))
    left,t=np.where(mask[:,1:]&mask[:,:-1])
    out={}
    for name,bound in zip(NAMES,LEVELS,strict=True):
        vals=rows[mask.ravel()]
        score=measurement(samples(vals,bound),per)
        a=(v>=bound).reshape(len(sites),PER*Q,WIDTH)
        coast={k:common(a[x,j],a[y,j],w) for k,(x,y,j,w) in pairs.items()}
        edge=common(a[left,t,-1:],a[left,t+1,:1],weights[left])
        inside=common(vals[:,1:]>=bound,vals[:,:-1]>=bound,per)
        score.update(exceedances=int((vals>=bound).sum()),companion=coast,
                     timeInside=inside,timeAcross=edge)
        out[name]=score
    return out


def audit(root,year):
    base=load(root,[year])
    with np.load(root/f'joint-{year}.npz',allow_pickle=False) as t:
        assert t['version']==VERSION and int(t['year'])==year
        wind,ids,inside=t['wind'],t['ids'],t['inside']
        seed=int(t['seed'])
        n=int(t['restored'])
    assert np.array_equal(base['site'],np.repeat(ids,PER*Q))
    assert wind.shape==(len(ids)*PER*Q,len(CASES),WIDTH)
    result=dict(version=VERSION,year=year,seed=seed,shape=list(wind.shape),restored=n,
        hash=sha256(wind.tobytes()).hexdigest(),tests={})
    for key,sel in [('time',ids//64<96),('sector',ids//64>=96)]:
        group=ids[sel]
        support=inside.reshape(len(ids),PER*Q)[sel]
        def records(array):
            return measure(array.reshape(len(ids),-1)[sel],group,support)
        scores=dict(observed=records(base['speed']))
        for j,name in enumerate(CASES):
            scores[name]=records(wind[:,j])
        result['tests'][key]=dict(n=int(support.size),inside=int(support.sum()),scores=scores)
    return result


if __name__=='__main__':
    root,q=map(Path,sys.argv[1:3])
    year=int(sys.argv[3])
    if len(sys.argv)==4:
        stream=json.loads((q/'cosine-1'/'2027808484.json').read_text())['streams']
        assert len(stream)==len(set(stream.values()))==14
        draw(root,year,stream['macroGeographySeed'])
    print(json.dumps(audit(root,year),indent=1,allow_nan=False))
