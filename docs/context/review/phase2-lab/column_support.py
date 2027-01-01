"""W2 reference support only. No imputed humidity, temperature, pressure or storms."""
from pathlib import Path
import sys
import json
import numpy as np
from roots import ALL,snapshot
from sphere import Planet
from pin import SHAPE
from phaseclock import Thermal
from thermo import G,saturation,specific,ZERO
from wind2 import training,load,KEYS


def layers(p):
    z=np.zeros(SHAPE)
    air=Thermal(p,z,z)
    cold=[air.level(k,np.where(air.north,0.,1.)) for k in range(21)]
    hot=[air.level(k,np.where(air.north,1.,0.)) for k in range(21)]
    pr,a,b=np.stack([np.stack([i,j,k]) for (i,j),(_,k) in zip(cold,hot,strict=True)],axis=1)
    assert np.all(np.diff(pr,axis=0)<0)
    # Verify both branches and the direction of their jump on this temperature support.
    test=np.unique(np.r_[np.linspace(min(a.min(),b.min()),max(a.max(),b.max()),100001),
                        np.nextafter(ZERO,0.),ZERO])
    assert np.all(np.diff(saturation(test))>=0)
    def cap(t):
        humid=specific(t,pr)
        return np.sum((pr[:-1]-pr[1:])*(humid[:-1]+humid[1:])/(2*G),axis=0)
    lower=cap(np.minimum(a,b))
    upper=cap(np.maximum(a,b))
    for j in (0.,.25,.5,.75,1.):
        ref,_,_,_=air.column(j,3600.)
        direct=cap((1-j)*a+j*b)
        assert np.allclose(direct,ref.capacity,rtol=3e-14,atol=1.e-12)
        assert np.all((direct>=lower-1.e-12)&(direct<=upper+1.e-12))
    return dict(p=pr[0].ravel(),t=np.stack([a[0],.5*(a[0]+b[0]),b[0],.5*(a[0]+b[0])]).reshape(4,-1),
        low=np.stack([cap(a),lower,cap(b),lower]).reshape(4,-1),
        high=np.stack([cap(a),upper,cap(b),upper]).reshape(4,-1))


def span(x):
    return [float(v) for v in np.quantile(x,[0,.25,.5,.75,.99,1])]


def contrast(x,h):
    return h.tree.query(h.scale(x),k=[h.k])[0].ravel()


def inputs(p,b,obs,mask):
    sat=obs['saturation'][8:,mask]
    t=obs['temperature'][8:,mask]
    wind=obs['windSpeed'][8:,mask]
    if not (np.allclose(b['t'][:,mask],t,atol=1.e-10,rtol=0.) and np.all(sat>=0) and np.all(wind>=0)):
        raise ValueError('wrong thermal, saturation or wind support')
    pr=np.broadcast_to(b['p'][mask],t.shape)
    lat=np.broadcast_to(np.sin(p.lat[mask]),t.shape)
    co=np.broadcast_to(np.array([1.,0.,-1.,0.])[:,None],t.shape)
    si=np.broadcast_to(np.array([0.,1.,0.,-1.])[:,None],t.shape)
    def at(k):
        return np.stack([t,sat*b[k][:,mask],pr,wind,lat,co,si],axis=2).reshape(-1,len(KEYS))
    return at('low'),at('high')


def survey(p,q,h,b,s,baseline):
    from roots import CONFIRMED
    m,x,o,w=snapshot(p,q,s)
    sea=x['z']<=0
    low,high=inputs(p,b,o,sea)
    assert np.all(low<=high)
    exact=np.repeat([True,False,True,False],sea.sum())
    assert np.array_equal(low[exact],high[exact])
    outside=(high<h.low)|(low>h.high)
    safe=(low>=h.low)&(high<=h.high)
    inside=safe.all(1)
    ambiguous=~(inside|outside.any(1))
    v=contrast(low[exact&inside],h)
    return dict(seed=s,origin=CONFIRMED[s]['origin'],nodes=int(sea.sum()),yearCells=len(low),
        knownExact=int(exact.sum()),insideExact=int((exact&inside).sum()),
        inside=int(inside.sum()),ambiguous=int(ambiguous.sum()),outside=int(outside.any(1).sum()),
        bySource=dict(zip(KEYS,outside.sum(0).tolist())),distance=span(v) if len(v) else None,
        fartherThan99=int((v>baseline).sum()),rangeLow=low.min(0).tolist(),rangeHigh=high.max(0).tolist(),
        width=span((high-low)[~exact,1]),constantPressureByCell=bool((np.ptp(low[:,2].reshape(4,-1),axis=0)==0).all()))


def main(q,root):
    h=training(root)
    test=load(root,[2021])['x']
    mask=((test>=h.low)&(test<=h.high)).all(1)
    d=contrast(test[mask],h)
    p=Planet()
    b=layers(p)
    items=[]
    for s in ALL:
        val=survey(p,q,h,b,s,np.quantile(d,.99))
        items.append(val)
        print(s,val['inside'],val['outside'],val['fartherThan99'],file=sys.stderr,flush=True)
    return dict(reanalysis=span(d),n=len(d),quantiles=[0,25,50,75,99,100],worlds=items)


if __name__=='__main__':
    print(json.dumps(main(*map(Path,sys.argv[1:3])),indent=1,allow_nan=False))
