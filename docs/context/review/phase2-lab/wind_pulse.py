"""Observed pressure-level recurrences. No weather generation or admission policy."""
import numpy as np
from scipy.ndimage import maximum_filter1d
from itertools import product
from wind_clock import LEVELS,WIDTH,YEAR

VERSION='lab-wind-level-crossings-1'
LEVEL=LEVELS[1]
FLOOR=(LEVELS[0]/LEVEL)**2
INDEX=('all','upper','strong','storm')
COLUMNS=('count','renewed','complete','sharp','left','right','area','peak','possible')


def validate(v,k):
    if (v.ndim!=2 or len(v)==0 or not np.isfinite(v).all() or np.any(v<0) or
        type(k)!=int or k<2 or v.shape[1]<=k):
        raise ValueError('incomplete or nonphysical wind observations')


def rising(y,window):
    # At transition t -> t+1, previous values t+1-window ... t.
    a=y[:,:-1]
    up=np.maximum(y[:,1:]-a,0.)
    past=maximum_filter1d(a,size=window,origin=(window-1)//2,axis=1,mode='constant',cval=0.)
    recurring=np.minimum(up,past-a)
    assert (recurring>=0).all()
    return up,recurring


def measures(v,window=WIDTH):
    validate(v,window)
    y=np.minimum((v/LEVEL)**2,1.)
    out=[]
    for j,z in enumerate([y,np.maximum(y-FLOOR,0.)/(1-FLOOR),*(v>=h for h in LEVELS)]):
        if j>=2:
            z=z.astype(float)
        d,again=rising(z,window)
        # Exclude an incomplete look-back only from the denominator that needs it.
        sharp=d if j<2 else np.maximum(y[:,1:]-y[:,:-1],0.)
        out.append(np.column_stack([d.sum(1),again[:,window-1:].sum(1),d[:,window-1:].sum(1),
            np.sum(d*sharp,1),z[:,0],z[:,-1],z.sum(1),z.max(1),np.full(len(z),z.shape[1]//2)]))
    fields=np.stack(out,1)
    n,r,c,k,left,right,a,m,w=fields.transpose(2,0,1)
    assert np.all((r<=c+1e-10)&(c<=n+1e-10)&(k<=n+1e-10)&(n<=w+1e-10)&(m<=1))
    return fields


def calculate(v,window=WIDTH):
    if v.ndim!=2 or not len(v):
        raise ValueError('missing wind series')
    return np.concatenate([measures(v[i:i+768],window)for i in range(0,len(v),768)])


def metrics(rows):
    a,b,c,d,_,_,_,_,n=np.moveaxis(rows,-1,0)
    def rate(x,y):
        return np.divide(x,y,out=np.full_like(x,np.nan,dtype=float),where=y>0)
    return np.stack((a/n,rate(b,c),rate(d,a)),axis=-1)


def moved(v):
    assert v.ndim==2 and v.shape[1]==YEAR and WIDTH==40
    # Fixed interleaving coprime to forty. Every address receives the same reordering.
    order=np.arange(WIDTH)*17%WIDTH
    idx=np.arange(YEAR).reshape(-1,WIDTH)[:,order].ravel()
    result=v[:,idx]
    assert np.array_equal(result[:,np.argsort(idx)],v)
    return result


def direct(z,k):
    parts=np.unique(np.r_[0.,z,1.])
    n=recur=complete=0.
    for lo,hi in zip(parts[:-1],parts[1:]):
        v=z>=hi
        for t in range(1,len(v)):
            if v[t] and not v[t-1]:
                n+=hi-lo
                if t>=k:
                    complete+=hi-lo
                    if v[t-k:t].any():
                        recur+=hi-lo
    return n,recur,complete


def controls():
    assert len(LEVELS)==2 and np.isclose(LEVEL,24.5)
    test=np.array(list(product([0.,12.,24.5],repeat=7)))
    equal=0
    for k in (2,3,4,5):
        d=calculate(test,k)
        for j,y in enumerate(test):
            v=direct((y/LEVEL)**2,k)
            np.testing.assert_allclose(d[j,0,:3],v,atol=2e-15,rtol=0.)
            equal+=1
    flat=np.full((2,YEAR),LEVEL)
    flat[0]=0
    a=metrics(calculate(flat))
    assert np.all(a[...,0]==0) and np.isnan(a[...,1:]).all()
    # High at the first step is left-censored. A return separated by exactly k still counts.
    alt=np.zeros((2,YEAR))
    alt[0,[0,40,41]]=LEVEL
    alt[1,[0,41,42]]=LEVEL
    u=calculate(alt)
    assert np.array_equal(u[:,3,0:3],[[1,1,1],[1,0,1]]) and (u[:,3,4]==1).all()
    assert np.array_equal(u[:,3,6:8],[[3,1],[3,1]])
    x=np.tile(np.r_[np.zeros(20),np.full(20,LEVEL)],(1,YEAR//40))
    p=calculate(x)
    q=calculate(moved(x))
    assert p[0,0,0]==36 and q[0,0,0]>36 and np.array_equal(p[:,:,6:],q[:,:,6:])
    up=np.tile(np.array([[0,LEVEL/2,LEVEL,0],[LEVEL/2,0,LEVEL,0]]),(1,YEAR//4))
    t=metrics(calculate(up))
    assert t[0,0,2]==.625 and t[1,0,2]>.625
    wrong=[(flat,0),(flat,1),(flat,YEAR),(flat,3.5),(flat[0],2),(flat[:0],20),
           (flat-1.,2),(np.full_like(flat,np.inf),2),(np.full_like(flat,np.nan),2)]
    for v,l in wrong:
        try:
            calculate(v,l)
        except ValueError:
            continue
        raise AssertionError('malformed wind clock accepted')
    return dict(integrals=equal,bad=len(wrong),sameAreaCounts=[p[0,0,0],q[0,0,0]],
        sharp=t[:,0,2].tolist(),returnAt40=u[:,3,1].tolist())


if __name__=='__main__':
    print(controls())
