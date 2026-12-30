"""Check pressure-crossing interpretation against archived speeds and timing controls."""
from pathlib import Path
import numpy as np
import sys,json
from wind_pulse import VERSION,INDEX,COLUMNS,WIDTH,YEAR,LEVELS,calculate,controls,moved,metrics
from weather_archive import source,FEATURE_NAMES,SITES,centers
from wind_load import spatial as coastal
from surface_events import get,sample,spatial,content,read,E

KEYS=('cadence','repeat','sharpness')


def number(v):
    assert not np.isinf(v)
    return float(v) if np.isfinite(v) else None


def summary(fields,w):
    n=len(w)
    valid=np.isfinite(metrics(fields))
    weighted=np.average(fields,axis=0,weights=w)
    overall=metrics(weighted)
    shares=np.average(valid.astype(float),axis=0,weights=w)
    return [dict(population=n,valid=valid[:,j].sum(0).tolist(),fraction=shares[j].tolist(),
             totals=row.tolist(),levels=list(map(number,overall[j]))) for j,row in enumerate(weighted)]


def score(a,b,w):
    hit=np.isfinite(a)&np.isfinite(b)
    mass=float(w[hit].sum()/w.sum())
    if not hit.any():
        return [mass,None,None,None,None]
    x,y=a[hit],b[hit]
    p=w[hit]/w[hit].sum()
    dx=x-x@p
    dy=y-y@p
    rms=lambda z:float(np.sqrt((z*z)@p))
    scale=rms(dx)*rms(dy)
    return [mass,float((y-x)@p),rms(y-x),rms(dx),float((dx*dy)@p/scale) if scale>1.e-20 else None]


def local(a,b,w):
    x=metrics(a)
    y=metrics(b)
    return {name:[score(x[:,j,q],y[:,j,q],w) for q in range(3)] for j,name in enumerate(INDEX)}


def calendars(v):
    v=v.reshape(-1,YEAR)
    p=calculate(v)
    for k,h in enumerate(LEVELS):
        mask=v>=h
        assert np.array_equal((mask[:,1:]&~mask[:,:-1]).sum(1),p[:,k+2,0])
        assert np.array_equal(mask.sum(1),p[:,k+2,6])
    shifted=calculate(moved(v))
    np.testing.assert_allclose(shifted[:,:,6:],p[:,:,6:],rtol=1.e-13,atol=1.e-14)
    twice=calculate(v,WIDTH*2)
    half=calculate(v,WIDTH//2)
    assert np.array_equal(p[:,:,[0,3]],half[:,:,[0,3]])
    assert np.array_equal(half[:,:,[0,3]],twice[:,:,[0,3]])
    down=[calculate(v[:,j::2],WIDTH//2)for j in range(2)]
    return dict(observed=p,reordered=shifted,short=half,long=twice,even=down[0],odd=down[1])


def archived(root,law,yr):
    record=next(t for t in (read(E/'surface-events.json')+read(E/'surface-independent.json'))if t['year']==yr)
    a=source(root,yr)
    xyz,w=centers(SITES)
    eta=spatial(record['seed'],yr,xyz)
    assert content(a)==record['source'] and record['law']==content(law)
    assert np.array_equal(w,a['area']) and content(dict(eta=eta))==record['noise']
    dry=a['dry']
    coast=np.zeros(len(dry),bool)
    water=dry==0
    coast[water]=coastal(dry.reshape(128,64),SITES[water])
    areas=dict(water=water,unseen=water&(SITES//64>=96),coast=coast,
          polar=water&(np.abs(xyz[:,2])>=np.sin(np.deg2rad(66.56))),mixed=(dry>0)&(dry<1),land=dry==1.)
    table=calendars(a['speed'])
    for k,mode in [('same','constant'),('memory','conditional')]:
        v=sample(law,a['x'].reshape(-1,len(FEATURE_NAMES)),eta,mode)
        assert content(dict(series=v))==record['fingerprints']['material-'+k]
        table[k]=calculate(v.reshape(-1,YEAR))
    stats={}
    for name,ids in areas.items():
        wt=w[ids]
        v={k:r[ids]for k,r in table.items()}
        for j,h in enumerate(LEVELS):
            for key,tag in [('observed','observed'),('memory','material-memory'),('same','material-same')]:
                ref=record['arms'][tag][name][j]
                raw=v[key][:,2+j]
                assert raw[:,6].sum()==ref['n']
                assert abs(np.average(raw[:,0],weights=wt)-ref['starts'])<1.e-10
        obs=v['observed']
        stats[name]=dict(measures={k:summary(r,wt)for k,r in v.items()},
            comparisons={k:local(obs,v[k],wt)for k in ('reordered','same','memory','even','odd')})
    print('archive',yr,np.round([stats['water']['measures'][k][0]['levels']for k in ('observed','reordered','same','memory')],4),file=sys.stderr,flush=True)
    return dict(year=yr,source=record['source'],noise=record['noise'],memory=record['fingerprints']['material-memory'],
            fields={k:content(dict(levels=v))for k,v in table.items()},stats=stats)


def inspect(root,years):
    t=get(root)
    return dict(version=VERSION,axes=INDEX,keys=KEYS,columns=COLUMNS,score=['joint','bias','RMSE','constant','r'],
        limits=LEVELS,law=content(t),tests=controls(),archive=[archived(root,t,y)for y in years])


if __name__=='__main__':
    years=list(map(int,sys.argv[2:])) or [2014,2015,2017,2018,2021]
    print(json.dumps(inspect(Path(sys.argv[1]),years),allow_nan=False,separators=(',',':')))
