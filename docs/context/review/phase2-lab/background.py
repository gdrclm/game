"""Measured leave-one-dekad-out context. Reanalysis never supplies a coastline or a wet mask."""
from pathlib import Path
import sys
import json
import numpy as np
from air_verify import verify,Planet,read,N,span as segments
from condensable import VERSION
from ledger5 import content,NAMES
from proof4 import fingerprint
from wind2 import training,KEYS
from blocks import PER,Q
from column_support import contrast,span
from simulation import save

MODE='sill-2-16-1'
E=Path(__file__).parent/'evidence'


def exclude(field):
    if field.shape[:2]!=(Q,PER) or not np.isfinite(field).all():
        raise ValueError('incomplete temporal support')
    return np.stack([field[:,:k].sum(1)+field[:,k+1:].sum(1) for k in range(PER)],1)/(PER-1)


def opened(clock,n):
    table=clock[:,NAMES.index('ocean')]
    if table.shape!=(Q*n,N//8):
        raise ValueError('clock grid')
    scale=np.zeros((Q*PER,N),np.int32)
    count=np.zeros(N,np.int32)
    for i,b in enumerate(table):
        wet=np.unpackbits(b,bitorder='little')
        count+=wet
        for k,r in segments(i,n):
            scale[k]+=r*wet
    assert (scale.sum(0)==count*PER).all() and (scale<=n).all()
    return scale.reshape(Q,PER,N)


def inputs(p,m,x,obs,fields,atlas):
    water=x['z']<=0
    cells=np.flatnonzero(water)
    coastal=(~water[p.neighbors[cells]]).any(1)
    hot=opened(fields['tick'],m['steps'])
    assert not hot[:,:,~water].any()
    assert np.all(atlas['blockWeight']==m['steps'])
    temp,vap=[exclude(atlas[k][:,:,cells]) for k in ('temperatureK','vapourKgM2')]
    wind=obs['windSpeed'][8:,cells]
    assert np.all(wind>=0) and np.allclose(wind,wind[:1],rtol=0.,atol=1.e-10)
    wc=atlas['pressurePa'][cells]
    values=np.stack([temp,vap,*[np.broadcast_to(z,temp.shape) for z in (
        wc,wind[:,None,:],np.sin(p.lat[cells]),np.array([1.,0.,-1.,0.])[:,None,None],
        np.array([0.,1.,0.,-1.])[:,None,None])]],3)
    # Site-major chronology. The sea height is zero, so the pressure is surface pressure.
    return dict(cells=cells,coast=coastal,x=np.moveaxis(values,2,0).copy(),
                opened=np.moveaxis(hot[:,:,cells],2,0).copy())


def checks():
    a=np.arange(4*9*15,dtype=float).reshape(4,9,15)
    for k in range(9):
        x=a.copy()
        x[:,k]+=1.e8
        assert np.array_equal(exclude(a)[:,k],exclude(x)[:,k])
        assert np.all(np.delete(exclude(a)-exclude(x),k,axis=1)<0)
    try:
        exclude(a[:,:8])
    except ValueError:
        return
    raise AssertionError('missing ten days')


def evaluate(out,p,h,s):
    m,x,obs,_,fields,atlas,_=verify(p,out,s,version=VERSION,mode=MODE)
    data=inputs(p,m,x,obs,fields,atlas)
    z=data['x'].reshape(-1,len(KEYS))
    freq=data['opened'].ravel()
    coastal=np.repeat(data['coast'],Q*PER)
    n=m['steps']
    assert np.isfinite(z).all() and z.shape[0]==freq.size and np.all(freq>=0)
    low=z<h.low
    high=z>h.high
    outer=(low|high).any(1)
    cut=read(E/'column.json')['reanalysis'][-2]
    # Exactly the same standardized coordinate and neighborhood as W3, no clipping.
    d=np.empty(len(z))
    for k in range(0,len(d),40000):
        d[k:k+40000]=contrast(z[k:k+40000],h)
    remote=d>cut
    def describe(mask):
        if not mask.any():
            return dict(cases=0)
        return dict(cases=int(mask.sum()),outside=int(outer[mask].sum()),remoteInside=int((remote&~outer&mask).sum()),
            low=low[mask].sum(0).tolist(),high=high[mask].sum(0).tolist(),radius=span(d[mask]),
            values=[span(col) for col in z[mask].T],active=int(freq[mask].sum()))
    result=dict(seed=s,origin=fingerprint(m),source=content(data),cells=len(data['cells']),n=n,k=h.k,ref=cut,
        all=describe(freq>=0),coast=describe(coastal),interior=describe(~coastal),
        open=describe(freq==n),fractional=describe((freq>0)&(freq<n)),closed=describe(freq==0),
        exposed=describe(freq>0),extrapolatedActive=int(freq[outer].sum()),
        distantActive=int(freq[~outer&remote].sum()),minima=h.low.tolist(),maxima=h.high.tolist(),keys=KEYS,
        negative=1,targetExclusions=9)
    arrays=dict(radius=d.reshape(data['x'].shape[:-1]),outside=outer.reshape(data['x'].shape[:-1]))
    result['evidence']=content(arrays)
    save(str(out/f'{s}-background.npz'),**arrays)
    print(s,len(z),result['all']['outside'],result['extrapolatedActive'],flush=True,file=sys.stderr)
    return result


if __name__=='__main__':
    checks()
    root=Path(sys.argv[1])
    p=Planet()
    h=training(root)
    print(json.dumps([evaluate(root,p,h,int(s)) for s in sys.argv[2:]],indent=1,allow_nan=False))
