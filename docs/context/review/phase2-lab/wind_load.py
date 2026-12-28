"""Climatic peak loads and event duty, matched to independent speed observations."""
from pathlib import Path
import json
from hashlib import sha256
import sys
import numpy as np
from wind3 import E,CASES,VERSION
from wind2 import training,load,weighted
from blocks import PER,Q,WIDTH,LEVELS
from column_support import contrast
from proof4 import read

def pressures(speed):
    if (speed.ndim!=2 or speed.shape[1]!=WIDTH or not np.isfinite(speed).all() or speed.min()<0.):
        raise ValueError('incomplete wind')
    q=(speed/LEVELS[1])**2
    return dict(peak=np.minimum(q.max(1),1.),mean=np.minimum(q,1.).mean(1),
        gale=(speed>=LEVELS[0]).mean(1),storm=(speed>=LEVELS[1]).mean(1))


def spatial(sea,site):
    land=sea>0
    before=np.roll(land,1,1)
    after=np.roll(land,-1,1)
    # Opposite meridians meet across the polar cap.
    before[:,0]=np.roll(land[:,0],64)
    after[:,-1]=np.roll(land[:,-1],64)
    mask=before|after|np.roll(land,1,0)|np.roll(land,-1,0)
    assert not land.ravel()[site].any()
    return mask.ravel()[site]


def score(x,y,weights,average):
    assert x.shape==y.shape==weights.shape and np.isfinite(x+y).all()
    if not len(x):
        return None
    ref,out=weighted(np.stack([x,y],1),weights)
    def loss(a):
        return float(np.sqrt(weighted((a-x)**2,weights)))
    a=x-ref
    b=y-out
    r=weighted(a*b,weights)
    z=np.sqrt(weighted(a*a,weights)*weighted(b*b,weights))
    return dict(n=len(x),observed=float(ref),model=float(out),bias=float(out-ref),rmse=loss(y),
                constantError=loss(average),correlation=float(r/z) if z else None)


def evaluate(truth,sim,w,mask,ref):
    def group(d):
        # Inside any group, only include times satisfying the stated support.
        use=mask.reshape(-1,d)
        total=use.sum(1)
        active=total>0
        def block(x):
            return np.where(use,x.reshape(-1,d),0.).sum(1)[active]/total[active]
        return score(block(truth),block(sim),np.where(use,w.reshape(-1,d),0.).sum(1)[active],ref)
    return dict(block=score(truth[mask],sim[mask],w[mask],ref),quarter=group(PER),year=group(Q*PER))


def result(root,h,year,ref):
    summary=read(E/('wind3.json' if year==2021 else 'wind-holdout.json'))
    assert summary['year']==year and summary['version']==VERSION
    with np.load(root/f'joint-{year}.npz') as raw:
        wind=raw['wind']
        assert raw['version']==VERSION and int(raw['seed'])==summary['seed']
        assert sha256(wind.tobytes()).hexdigest()==summary['hash']
        inside=raw['inside']
        pred=pressures(wind[:,CASES.index('both')])
    data=load(root,[year])
    obs=pressures(data['speed'])
    w=data['width']
    with np.load(root/f'blocks-{year}.npz') as a:
        coast=spatial(a['sea'],data['site'])
    x=data['x']
    assert np.array_equal(((x>=h.low)&(x<=h.high)).all(1),inside)
    radius=contrast(x,h)
    limit=read(E/'column.json')['reanalysis'][-2]
    near=radius<=limit
    known=(data['site']//64<96)
    ice=data['ice']
    flags=dict(time=inside&known,sector=inside&~known,coast=inside&coast,away=inside&~coast,
          ice=inside&(ice>0),clear=inside&(ice==0),missing=inside&~np.isfinite(ice),
          outside=~inside,local=inside&near,remote=inside&~near)
    scores={}
    for name,mask in flags.items():
        scores[name]={key:evaluate(obs[key],pred[key],w,mask,ref[key]) for key in pred}
    print(year,len(inside),int(inside.sum()),file=sys.stderr,flush=True)
    return dict(year=year,hash=summary['hash'],percentile99=limit,scores=scores)


def check():
    unit=np.zeros((4,WIDTH))
    unit[1,0]=17.2
    unit[2,0]=24.5
    unit[3,:]=2*24.5
    p=pressures(unit)
    assert np.array_equal(p['peak'],[0.,(17.2/24.5)**2,1.,1.])
    assert np.array_equal(p['storm'],[0.,0.,1/WIDTH,1.])
    assert np.array_equal(p['gale'],[0.,1/WIDTH,1/WIDTH,1.])
    assert np.isclose(p['peak'][1],WIDTH*p['mean'][1])
    for value in (unit-1.,unit[1:,:-1],unit*np.nan):
        try:
            pressures(value)
        except ValueError:
            continue
        raise AssertionError('missing wind accepted')


if __name__=='__main__':
    check()
    root=Path(sys.argv[1])
    h=training(root)
    ref={k:float(weighted(a,h.w)) for k,a in pressures(h.data['speed']).items()}
    output=dict(unc=ref,negative=3,checks=[result(root,h,y,ref) for y in (2021,2018)])
    print(json.dumps(output,indent=1,allow_nan=False))
