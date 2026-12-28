"""Availability-limited two-reservoir partition, tested with held pressure-level measurements."""
from pathlib import Path
import json
import sys
import numpy as np
from profile_ratio import LOW,measure,setup,TRAIN,HOLDOUT,FILE,E,sha,read,ZERO

OBS=E/'profile-exchange.json'
KNOTS=np.array([500,600,700,850,925,1000],dtype=float)*100


def split(total,L,H,k):
    total,L,H,k=np.broadcast_arrays(total,L,H,k)
    if (np.any(k<=0.) or np.any(L<=0.) or np.any(H<=0.) or np.any(total<0.)
        or not np.isfinite(total+L+H+k).all() or np.any(total>L+H)):
        raise ValueError('invalid column')
    x=equilibrium(total,L,H,k)
    y=total-x
    assert np.all((x>=0.)&(y>=0.)&(x<=L+1.e-10)&(y<=H+1.e-10))
    return x,y


def equilibrium(z,L,H,k):
    # Physical root of (z-x)(L-x) = k*x*(H-z+x). Rational form includes k=1.
    d=1.-k
    b=L+k*H+d*z
    root=np.sqrt(b*b-4*d*z*L)
    den=b+root
    a=np.divide(2*z*L,den,out=np.zeros_like(b),where=b>=0)
    if np.any(b<0):
        neg=b<0
        a[neg]=(b[neg]-root[neg])/(2*d[neg])
    # The limiting solutions are exact at an empty or full column.
    return np.minimum(np.maximum(a,np.maximum(0.,z-H)),np.minimum(z,L))


def fit(data):
    v,u,l,h,w,_,_,bottom,_=data.T
    z=w/(l+h)
    if not np.array_equal(np.unique(bottom),KNOTS):
        raise ValueError('incomplete pressure support')
    lower=u*(l-v)
    upper=v*(h-u)
    rows=[]
    for p in KNOTS:
        a=bottom==p
        down=z[a]@lower[a]
        up=z[a]@upper[a]
        assert down>0 and up>0
        rows.append(dict(p=float(p),n=int(a.sum()),down=float(down),up=float(up),k=float(down/up)))
    return rows


def factor(p,rows):
    p=np.asarray(p)
    coords=np.array([r['p'] for r in rows])
    rates=np.array([r['k'] for r in rows])
    if not (np.array_equal(coords,KNOTS) and np.all(rates>0) and np.all(p>=coords[0]) and
            np.isfinite(rates).all() and np.isfinite(p).all()):
        raise ValueError('pressure or calibration outside support')
    # No below-ground pressure knot. The bottom measured layer ends at 1000 hPa.
    return np.interp(np.log(p),np.log(coords),rates)


def score(data,coef):
    v,u,l,h,w,s,t,b,p=data.T
    z=v+u
    raw=z*(l/(l+h))
    grid=factor(b,coef)
    cont=factor(p,coef)
    aligned,_=split(z,l,h,grid)
    interp,_=split(z,l,h,cont)
    same,_=split(z,l,h,1.)
    assert np.allclose(same,raw,atol=2.e-13,rtol=2.e-13)
    def group(part):
        y=w[part]
        if not len(y):
            return None
        def avg(value):
            return float(np.average(value[part],weights=y))
        def assess(x):
            err=x-v
            return dict(rmse=float(np.sqrt(avg(err**2))),mae=avg(abs(err)),bias=avg(err),fraction=avg(abs(err)/l),
                full=avg(x>=l))
        return dict(n=len(y),equal=assess(same),knots=assess(aligned),continuous=assess(interp))
    areas={'all':w>0,'sea':s==0.,'land':s==1.,'coast':(s>0.)&(s<1.),'warm':t>=ZERO,'cold':t<ZERO}
    for k in KNOTS:
        areas['level'+str(int(k/100))]=b==k
    return {k:group(i) for k,i in areas.items()}


def extract(get,part,years):
    events=[]
    subset=[]
    for y in years:
        for j in range(4):
            x=get(y,j,part,sphere=True)
            record,rows=measure(x,surface=True)
            assert np.all(rows[:,8]>rows[:,7])
            events.append(record)
            subset.append(rows)
    return events,np.concatenate(subset,axis=0)


def analytical():
    z=np.linspace(0,1,1001)
    err=0.
    count=0
    for l in (.01,.125,.25,.5,.75,.99):
        h=1-l
        last=None
        for k in (.01,.1,.25,.5,1.,2.,4.,100.):
            a,b=split(z,l,h,k)
            err=max(err,float(np.max(abs(b*(l-a)-k*a*(h-b)))))
            assert np.allclose(a+b,z,atol=2.e-14,rtol=0.)
            assert np.all(np.diff(a)>=-1.e-13)&np.all(np.diff(b)>=-1.e-13)
            if last is not None:
                assert np.all(a<=last+1.e-13)
            last=a
            count+=len(z)
    assert err<1.e-12
    for bad in ((-1.,1.,1.,1.),(3.,1.,1.,1.),(1.,1.,1.,0.),(.5,0.,1.,1.),(.5,np.nan,1.,1.)):
        try:
            split(*bad)
        except ValueError:
            pass
        else:
            raise RuntimeError('invalid input')
    return dict(cases=count,negative=5,residual=err)


def main(out):
    proof=analytical()
    get=setup(out)
    scores={}
    cases=[]
    for k,years in [('development',TRAIN),('sector',TRAIN),('held',[HOLDOUT])]:
        reads,sample=extract(get,k,years)
        cases+=reads
        if k=='development':
            coef=fit(sample)
            pressure=[float(f(sample[:,-1])) for f in (np.min,np.max)]
        scores[k]=score(sample,coef)
        del sample
    assert cases==read(E/'profile-ratio.json')['inputs']
    return dict(source=sha(FILE.read_bytes()),low=LOW,proof=proof,calibration=coef,pressure=pressure,scores=scores)


if __name__=='__main__':
    print(json.dumps(main(Path(sys.argv[1])),indent=1,allow_nan=False))
