"""Estimate a single mass-partition closure and test it on space, time and pressure supports."""
from pathlib import Path
import numpy as np
import sys
import json
from profile_measure import P,PRESSURE,G,specific,ZERO,setup,YEARS,TRAIN,HOLDOUT,FILE,E,sha
from vertical import LOW
from proof4 import read

CONFIG=E/'profile-ratio.json'


def target(total,lower,upper,eta):
    if (not 0<eta<np.inf or np.any(lower<=0) or np.any(upper<=0)
        or np.any(total<0) or not np.isfinite(total+lower+upper).all()
        or np.any(total>lower+upper+1.e-10)):
        raise ValueError('bad column')
    d=np.minimum(lower,np.maximum(total-upper,total*(lower/(lower+eta*upper))))
    return d,total-d


def decompose(values,p0):
    # Work in pressure mass: exclude below-surface levels entirely. Exact trapezoid on a partial interval.
    boundary=p0-(p0-PRESSURE[0])*LOW
    total=0.
    ground=0.
    for j in range(len(PRESSURE)-1):
        p,q=PRESSURE[j:j+2]
        lo,hi=values[j:j+2]
        total=total+(p0>=q)*((q-p)/(2*G))*(lo+hi)
        dp=np.maximum(q-np.maximum(p,boundary),0.)
        ground=ground+(p0>=q)*dp/G*(hi+.5*(lo-hi)*dp/(q-p))
    return ground,total-ground


def measure(sample,*,surface=False):
    k=np.searchsorted(PRESSURE,sample['p'],side='left')-1
    assert np.min(k)>1
    p0=PRESSURE[k]
    q=sample['q']
    cap=specific(sample['t'],P)
    V,U=decompose(q,p0)
    L,H=decompose(cap,p0)
    neg=((q<0)&(P<=p0)).any(0)
    invalid=(U>H)|(V>L)
    valid=~(neg|invalid)
    assert np.all(V[valid]>=0)&np.all(U[valid]>=0) and np.all(L>0.) and np.all(H>0.)
    d={k:sample[k] for k in ('year','quarter','block','part')}
    d.update(count=len(k),negative=int(neg.sum()),outside=int((invalid&~neg).sum()),valid=int(valid.sum()),
             excessWhole=int(((U+V>L+H)&~neg).sum()))
    assert d['negative']+d['outside']+d['valid']==d['count']
    c=np.stack([V,U,L,H,sample['w'],sample['fraction'],sample['surface'],p0],axis=1)
    if surface:
        c=np.column_stack([c,sample['p']])
    return d,c[valid]


def ratio(data):
    v,u,l,h,w=data[:,:5].T
    return float((w@u)/(w@(h*(v/l))))


def forecast(data,eta):
    v,u,l,h,w,s,t,p0=data.T
    z=v+u
    predictions={}
    for name,r in [('equal',1.),('measured',eta)]:
        a,b=target(z,l,h,r)
        assert np.allclose(z,a+b,rtol=1.e-14,atol=1.e-12)
        assert np.all((b>=0)&(a>=0)&(a<=l+1.e-10)&(b<=h+1.e-10))
        if r==1.:
            assert np.allclose(a/l,b/h,rtol=2.e-13,atol=2.e-13)
        predictions[name]=(a-v,a>=l)
    def inspect(mask):
        if not mask.any():
            return None
        weights=w[mask]
        def avg(y):
            return float(np.average(y[mask],weights=weights))
        d=dict(n=int(mask.sum()),lowerKg=avg(v),upperKg=avg(u),meanSurface=avg(t),
               lowFraction=avg(v/l),highFraction=avg(u/h))
        for name,(err,full) in predictions.items():
            d[name]=dict(bias=avg(err),mae=avg(abs(err)),rmse=float(np.sqrt(avg(err**2))),
                full=avg(full),absFraction=avg(abs(err)/l))
        return d
    bins={'all':w>0,'sea':s==0.,'land':s==1.,'coast':(s>0.)&(s<1.),'warm':t>=ZERO,'cold':t<ZERO}
    for k in np.unique(p0):
        bins['level'+str(int(k/100))]=p0==k
    return {k:inspect(i) for k,i in bins.items()}


def controls():
    p0=PRESSURE[2:]
    q=np.ones((len(PRESSURE),len(p0)))*.001
    g,h=decompose(q,p0)
    assert np.allclose(g/(g+h),LOW,rtol=2.e-13,atol=0.)
    assert np.allclose(g+h,.001*(p0-PRESSURE[0])/G,rtol=2.e-13,atol=0.)
    q[P>p0]=5.
    r,s=decompose(q,p0)
    assert np.array_equal(g,r) and np.array_equal(h,s)
    # A cut which spans more than one pressure interval must not overcount the completed interval.
    linear=np.broadcast_to(P*1.e-7,q.shape)
    low,high=decompose(linear,p0)
    edge=p0-LOW*(p0-PRESSURE[0])
    assert np.allclose(low,1.e-7*(p0**2-edge**2)/(2*G),rtol=3.e-14,atol=0.)
    assert np.allclose(high,1.e-7*(edge**2-PRESSURE[0]**2)/(2*G),rtol=3.e-14,atol=0.)
    for eta in (.1,.5,1.,2.,10.):
        x=np.linspace(0,1,1001)
        a,b=target(x,.3,.7,eta)
        assert np.allclose(a+b,x) and np.all(np.diff(a)>=-1.e-15) and np.all(np.diff(b)>=-1.e-15)
    for bad in ((-1.,1.,1.,1.),(3.,1.,1.,1.),(1.,1.,1.,0.),(.5,0.,1.,1.),(.5,np.nan,1.,1.)):
        try:
            target(*bad)
        except ValueError:
            pass
        else:
            raise RuntimeError('invalid input')


def main(out):
    controls()
    get=setup(out)
    results,table=[],{}
    def extract(part):
        inputs=[]
        for year in ([HOLDOUT] if part=='held' else TRAIN):
            for j in range(4):
                record,c=measure(get(year,j,part,sphere=True))
                results.append(record)
                inputs.append(c)
        return np.concatenate(inputs,axis=0)
    sample=extract('development')
    eta=ratio(sample)
    assert 0<eta<1
    table['development']=forecast(sample,eta)
    del sample
    for part in ('sector','held'):
        table[part]=forecast(extract(part),eta)
    return dict(reference=sha(FILE.read_bytes()),low=LOW,eta=eta,inputs=results,scores=table)


def calibration():
    r=read(CONFIG)
    if r['reference']!=sha(FILE.read_bytes()) or r['low']!=LOW or not 0<r['eta']<=1.:
        raise ValueError('unexpected closure')
    return r['eta']


if __name__=='__main__':
    print(json.dumps(main(Path(sys.argv[1])),indent=1,allow_nan=False))
