"""Coincident water and wind diagnostic, independent of navigation and admission."""
from pathlib import Path
import numpy as np
from scipy.special import ndtr
import sys
import json
from wind_compare import interpolation,interventions,autoregress,normals,SITES,WIDTH,PER,Q
from wind_law import draw,save,unpack
from wind_native import Planet,build,reach,PROFILE,MODE,E,law,moments,diagnose,read,content,fingerprint
from physical_access import states,bind
from blocks import LEVELS
from background import opened
from synoptic_cov import VERSION as INNOVATIONS

VERSION='lab-wind-six-hour-1'
SLOTS=WIDTH*PER
YEAR=Q*SLOTS


def overlaps(n):
    if type(n)!=int or n<=0:
        raise ValueError('invalid native interval')
    i=np.arange(n)*SLOTS
    j=np.arange(SLOTS)[:,None]*n
    size=np.maximum(0,np.minimum(i+SLOTS,j+n)-np.maximum(i,j))
    assert np.all(size.sum(0)==SLOTS) and np.all(size.sum(1)==n)
    return size


def align(a,n):
    if len(a)!=Q*n or a.ndim!=2 or a.dtype!=np.bool_:
        raise ValueError('water clock')
    z=np.zeros((Q,SLOTS,a.shape[1]),np.int32)
    weights=overlaps(n)
    for k,j in zip(*np.where(weights),strict=True):
        z[:,k]+=a[j::n]*int(weights[k,j])
    assert np.array_equal(z.sum(1),a.reshape(Q,n,-1).sum(1)*SLOTS)
    return z.reshape(YEAR,-1).T


def ranks(seed,xyz):
    if len(xyz)==0:
        raise ValueError('empty sample')
    cfg=read(E/'synoptic-cov.json')
    assert cfg['version']==INNOVATIONS
    # The accumulation order defining a row must not depend on the set of other addresses.
    a=interpolation(xyz,reach())
    a.sort_indices()
    # Renormalization after an unordered sum does not guarantee bitwise equality.
    # Recover unnormalized weights in canonical support order.
    from synoptic_cov import centers
    grid,area=centers(SITES)
    for k in range(0,len(xyz),512):
        sl=slice(a.indptr[k],a.indptr[min(k+512,len(xyz))])
        row=np.repeat(np.arange(k,min(k+512,len(xyz))),np.diff(a.indptr[k:k+513]))
        col=a.indices[sl]
        r=xyz[row]-grid[col]
        a.data[sl]=np.exp(-2.*np.sum(r*r,axis=1)/reach()**2)*np.sqrt(area[col])
    length=np.sqrt(np.add.reduceat(a.data**2,a.indptr[:-1]))
    a.data/=np.repeat(length,np.diff(a.indptr))
    assert np.isfinite(a.data).all() and (length>0).all()
    noise=normals(seed,3,SITES,YEAR)
    latent=np.empty((len(xyz),YEAR))
    for j in range(0,YEAR,48):
        latent[:,j:j+48]=a@np.ascontiguousarray(noise[:,j:j+48])
    return ndtr(autoregress(latent,cfg['lags']['1'])).reshape(-1,WIDTH)


def samples(values,clock,n,level):
    # Half-open hourly slots. Count event duration on the atmospheric source only.
    hits=values>=level
    assert clock.shape==values.shape and clock.min()>=0 and clock.max()<=n
    starts=hits&~np.pad(hits[:,:-1],((0,0),(1,0)))
    ends=hits&~np.pad(hits[:,1:],((0,0),(0,1)))
    i,k=np.where(starts)
    j,h=np.where(ends)
    assert np.array_equal(i,j) and np.all(h>=k)
    whole=(k>0)&(h<YEAR-1)
    assert (h-k+1).sum()==hits.sum()
    peaks=np.maximum.reduceat(np.where(hits,values,0.).ravel(),i*YEAR+k) if len(k) else np.array([])
    exact=int(clock[hits].sum())
    shifted=int(np.roll(clock,SLOTS,axis=1)[hits].sum())
    would=int(np.repeat(clock.reshape(-1,Q,SLOTS).sum(2)>0,SLOTS,axis=1)[hits].sum())
    assert 0<=exact<=would*n<=hits.sum()*n
    return dict(level=level,episodes=int(len(k)),left=int(hits[:,0].sum()),right=int(hits[:,-1].sum()),
        complete=int(whole.sum()),hours=float(6*(h-k+1)[whole].mean()) if whole.any() else None,
        maxWind=float(peaks[whole].mean()) if whole.any() else None,exceed=int(hits.sum()),
        allHours=int(6*hits.sum()),openUnits=exact,shiftedUnits=shifted,quarterUnits=would*n,
        openHours=6.*exact/n,shiftedHours=6.*shifted/n)


def controls():
    tested=[]
    for n in (1,9,359,360,361,671,758,1342):
        seq=np.arange(Q*n)
        x=np.stack((seq%5==1,seq%2==0,seq>Q*n//2,seq<0,seq>=0),axis=1)
        clock=align(x,n)
        for k in range(x.shape[1]):
            want=np.repeat(x[:,k],SLOTS).reshape(YEAR,n).sum(1)
            assert np.array_equal(clock[k],want)
        tested.append(n)
    v=np.zeros((2,YEAR))
    v[0,0]=24.5
    v[0,10:13]=[24.5,31.,29.]
    v[0,-1]=28.
    v[1,353:364]=25.
    c=np.ones(v.shape,np.int32)
    c[0,11]=0
    z=samples(v,c,1,24.5)
    assert z['complete']==2 and z['episodes']==4 and z['hours']==42. and z['maxWind']==28.
    assert z['openHours']==z['allHours']-6. and z['quarterUnits']==z['exceed']
    assert samples(v,c*0,1,24.5)['openHours']==0.
    assert samples(v*0,c,1,24.5)['complete']==0
    return dict(align=tested,event=z)


def experiment(out,p,table,M,row,seal):
    m,x,obs,_,f,atm,clock=bind(p,out,row)
    n=m['steps']
    s=m['seed']
    if (s!=seal['seed'] or fingerprint(m)!=seal['origin'] or content(table)!=seal['law']
          or content(M)!=seal['moments'] or fingerprint(m['streams'])!=seal['streams']
          or fingerprint(m['W'])!=seal['W']):
        raise ValueError('mismatched wind dependencies')
    x0=build(p,m,x,obs,atm)
    assert content(dict(ctx=x0))==seal['signature']
    context=x0.reshape(-1,x0.shape[-1])
    d,_,_=diagnose(table,M,context)
    arr={k:v.reshape(x0.shape[:-1]) for k,v in d.items()}
    assert content(arr)==seal['evidence']
    seed=m['streams']['macroGeographySeed']
    u=ranks(seed,p.xyz)
    h=content(dict(u=u))
    sample=np.arange(len(p.xyz)-1,-1,-277)
    part=u.reshape(-1,YEAR)[sample].reshape(-1,WIDTH)
    assert np.array_equal(ranks(seed,p.xyz[sample]),part)
    assert not np.array_equal(ranks(seed^1,p.xyz[sample]),part)
    effects=interventions(table,context[::313],u[::313])
    wet=x['z']<=0
    speed=np.empty(u.shape,np.uint16)
    for j in range(0,len(u),8192):
        sl=slice(j,j+8192)
        y=draw(table,d['leaf'][sl],u[sl])
        b=np.floor(y*10).astype(np.uint16)
        assert np.array_equal(y,(b+.5)*.1)
        speed[sl]=b
    assert content(dict(u=u))==h
    del u
    speed=speed.reshape(-1,YEAR)
    assert np.array_equal(speed[sample],np.floor(draw(table,arr['leaf'][sample].ravel(),part)*10).astype(np.uint16).reshape(-1,YEAR))
    cells=np.flatnonzero(wet)
    v=(speed[cells]+.5)*.1
    time=np.unpackbits(f['tick'][:,2],axis=1,bitorder='little').astype(bool)
    assert not time[:,~wet].any()
    exposure=align(time[:,cells],n)
    check=opened(f['tick'],n)[:,:,cells]
    assert np.array_equal(exposure.reshape(len(cells),Q,PER,WIDTH).sum(3),np.moveaxis(check,2,0)*WIDTH)
    results=[samples(v,exposure,n,k) for k in LEVELS]
    assert results[1]['allHours']<=results[0]['allHours']
    dest=out/m['mode']/f'{s}-six-hour.npz'
    save(str(dest),bins=speed)
    series=content(dict(bins=speed))
    assert series==content(unpack(dest))
    report=dict(version=VERSION,seed=s,weatherSeed=seed,year=3,namespace=INNOVATIONS,physical=fingerprint(m),
        W=seal['W'],streams=seal['streams'],ledger=fingerprint(clock),law=content(table),
        climate=seal['evidence'],weather=series,rank=h,intervention=effects,restored=len(sample),
        clock=content(dict(visible=exposure)),waterCells=len(cells),n=n,liquidUnits=int(exposure.sum()),
        cells=int(len(p.xyz)),slots=YEAR,episodes=results)
    print(s,series,results,file=sys.stderr,flush=True)
    return report


if __name__=='__main__':
    out=Path(sys.argv[1])
    p=Planet()
    d=law(out)
    M,_=moments(out,d)
    print(json.dumps(dict(controls=controls(),worlds=[experiment(out,p,d,M,row,stamp)
        for row,stamp in zip(states()[:2],read(E/'wind-native.json'),strict=True)]),allow_nan=False,indent=1))
