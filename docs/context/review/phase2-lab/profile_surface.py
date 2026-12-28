"""Independent geometric land fraction in the balance of upward and downward transfers."""
from pathlib import Path
import numpy as np
import sys
import json
from profile_exchange import E,ZERO,LOW,TRAIN,HOLDOUT,FILE,setup,extract,sha,read,split,KNOTS

SOURCE=E/'profile-surface.json'


def fit(data):
    v,u,l,h,w,s=data[:,:6].T
    z=w/(l+h)
    down=u*(l-v)*z
    up=v*(h-u)*z
    w0,w1=s,1-s
    basis=np.stack([w0,w1],1)
    normal=basis.T@(up[:,None]*basis)
    rhs=basis.T@down
    k=np.linalg.solve(normal,rhs)
    assert np.isfinite(k).all() and (k>0).all()
    assert np.allclose(basis.T@(down-up*(basis@k)),0.,atol=1.e-10*rhs.min(),rtol=0.)
    return dict(land=float(k[0]),sea=float(k[1]),normal=normal.tolist(),rhs=rhs.tolist())


def coefficient(land,coef):
    if np.any((land<0)|(land>1)) or not np.isfinite(land).all():
        raise ValueError('surface support')
    return land*coef['land']+(1.-land)*coef['sea']


def score(data,coef):
    v,u,l,h,w,s,t,b,p=data.T
    z=v+u
    raw=z*(l/(l+h))
    physical=coefficient(s,coef)
    measured,_=split(z,l,h,physical)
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
        return dict(n=len(y),equal=assess(raw),measured=assess(measured))
    areas={'all':w>0,'sea':s==0.,'land':s==1.,'coast':(s>0.)&(s<1.),'warm':t>=ZERO,'cold':t<ZERO}
    for zone in ('sea','land','coast'):
        for season in ('warm','cold'):
            areas[zone+'-'+season]=areas[zone]&areas[season]
    for k in KNOTS:
        areas['level'+str(int(k/100))]=b==k
    return {k:group(i) for k,i in areas.items()}


def main(out):
    get=setup(out)
    scores={}
    cases=[]
    for k,years in [('development',TRAIN),('sector',TRAIN),('held',[HOLDOUT])]:
        reads,sample=extract(get,k,years)
        cases+=reads
        if k=='development':
            coef=fit(sample)
        scores[k]=score(sample,coef)
        del sample
    assert cases==read(E/'profile-ratio.json')['inputs']
    return dict(source=sha(FILE.read_bytes()),low=LOW,calibration=coef,scores=scores)


if __name__=='__main__':
    print(json.dumps(main(Path(sys.argv[1])),indent=1,allow_nan=False))
