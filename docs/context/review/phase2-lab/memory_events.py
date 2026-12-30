"""Conditional rank memory on a fixed quadrature. Conserve marginals across calendar seams."""
import sys,json
import numpy as np
from pathlib import Path
from scipy.special import ndtr
from wind_memory import VERSION,retrieve,material,METHODS,KINDS,decode,draw,WIDTH,FEATURE_NAMES,ANNUAL
from spell_events import compare,source,centers,SITES,SLOTS,E,content,read
from wind_compare import interpolation,normals,autoregress
from synoptic_cov import VERSION as PRIMARY
from wind_law import LEVELS


def spatial(seed,year,xyz,*,native=False):
    if not len(xyz):
        raise ValueError('empty sphere')
    props=read(E/'synoptic-cov.json')
    assert props['version']==PRIMARY
    from wind_native import reach
    length=reach() if native else props["scaleChord"]
    grid,area=centers(SITES)
    a=interpolation(xyz,length)
    a.sort_indices()
    # Canonical sparse sums make the field invariant to a permutation of addresses.
    for j in range(0,len(xyz),512):
        sl=slice(a.indptr[j],a.indptr[min(j+512,len(xyz))])
        row=np.repeat(np.arange(j,min(j+512,len(xyz))),np.diff(a.indptr[j:j+513]))
        col=a.indices[sl]
        r=xyz[row]-grid[col]
        a.data[sl]=np.exp(-2.*np.sum(r*r,axis=1)/length**2)*np.sqrt(area[col])
    denom=np.sqrt(np.add.reduceat(a.data**2,a.indptr[:-1]))
    a.data/=np.repeat(denom,np.diff(a.indptr))
    assert np.isfinite(a.data).all() and (denom>0).all()
    noise=normals(seed,year,SITES,SLOTS)
    latent=np.empty((len(xyz),SLOTS))
    for j in range(0,SLOTS,48):
        latent[:,j:j+48]=a@np.ascontiguousarray(noise[:,j:j+48])
    return latent


def tag(x,t,tab,method):
    level=METHODS.index(method)
    rows=decode(t,x)
    surface=material(x)
    if not len(rows) or len(rows)%ANNUAL:
        raise ValueError('expected complete calendar')
    block=surface.reshape(-1,ANNUAL)
    if not np.all(block==block[:,0:1]):
        raise ValueError('surface transition inside stationary year')
    depth=tab['depth'][level,surface,rows]
    group=tab['lookup'][level,surface,rows]
    return group,tab['across'][level,block[:,0]],depth


def path(eta,slope,join):
    if (slope.shape!=(len(eta),ANNUAL) or eta.shape!=(len(eta),SLOTS)
            or not np.isfinite(eta).all() or not np.all(np.abs(slope)<1)
            or join.shape!=(len(eta),) or not np.all(np.abs(join)<1)):
        raise ValueError('invalid conditional memory')
    process=eta.copy(order='F')
    same=np.sqrt(1.-slope*slope)
    extra=np.sqrt(1.-join*join)
    for k in range(1,SLOTS):
        q,off=divmod(k,WIDTH)
        a,b=(slope[:,q],same[:,q]) if off else (join,extra)
        process[:,k]=a*process[:,k-1]+b*process[:,k]
    return np.ascontiguousarray(process)


def response(t,tab,x,eta,method,fixed=None):
    rows,between,dist=tag(x,t,tab,method)
    if len(eta)*ANNUAL!=len(x):
        raise ValueError('foreign addresses')
    if fixed is not None:
        z=fixed
    else:
        z=path(eta,tab['rho'][rows].reshape(len(eta),-1),between)
    return draw(tab,rows,ndtr(z.reshape(-1,WIDTH)))


def census(a,x,method,t,tab):
    groups,_,d=tag(x,t,tab,method)
    kind=material(x)
    report={}
    for k,name in enumerate(KINDS):
        select=kind==k
        n=tab['count'][groups[select]]
        m=d[select]
        report[name]=dict(rows=len(m),min=int(n.min()),pools=int(len(np.unique(groups[select]))),
            raised=int((m>0).sum()),depth=int(m.max()))
    return report


def run(root,year,t,tab):
    if year not in (2017,2015,2018,2021):
        raise ValueError('development year or unknown source')
    a=source(root,year)
    seed=read(E/'wind3.json')['seed']
    xyz,w=centers(SITES)
    eta=spatial(seed,year,xyz)
    sub=np.arange(0,len(xyz),97)[::-1]
    assert np.array_equal(eta[sub],spatial(seed,year,xyz[sub]))
    x=a['x'].reshape(-1,len(FEATURE_NAMES))
    rho=read(E/'synoptic-cov.json')['lags']['1']
    fixed=autoregress(eta,rho)
    assert np.array_equal(fixed[sub],path(eta[sub],np.full((len(sub),ANNUAL),rho),np.full(len(sub),rho)))
    previous=next(m for m in read(E/'spell-events.json') if m['year']==year)
    assert previous['source']==content(a) and previous['seed']==seed
    observed=compare(a,a['speed'])
    assert observed==previous['arms']['observed']
    result=dict(version=VERSION,year=year,seed=seed,law=content(tab),source=previous['source'],
                noise=content(dict(eta=eta)),recovered=len(sub),support={},fingerprints={},arms=dict(observed=observed))
    for method in METHODS:
        result['support'][method]=census(a,x,method,t,tab)
        for tag0,field in [('same',fixed),('memory',None)]:
            key=method+'-'+tag0
            v=response(t,tab,x,eta,method,field)
            if method=='all' and field is not None:
                assert np.array_equal(v,draw(t,decode(t,x),ndtr(fixed.reshape(-1,WIDTH))))
            result['arms'][key]=compare(a,v)
            result['fingerprints'][key]=content(dict(series=v))
            brief=result['arms'][key]
            print(year,key,[(k,round(brief[k][0]['starts'],4),round(brief[k][0]['duration'] or 0,2),
                 round(brief[k][0]['across'] or 0,2)) for k in ('water','land')],file=sys.stderr,flush=True)
            del v
    return result


if __name__=='__main__':
    root=Path(sys.argv[1])
    t,tab=retrieve(root)
    years=list(map(int,sys.argv[2:])) or [2017,2015,2018,2021]
    print(json.dumps([run(root,y,t,tab) for y in years],indent=1,allow_nan=False))
