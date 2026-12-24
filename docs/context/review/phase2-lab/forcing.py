"""Offline bounds on the already committed column and wind sources. No reservoir is advanced."""
from pathlib import Path
import sys
import json
import numpy as np
from lab5 import HOME,PRIOR
from join5 import ALL
from calendar5 import Schedule
from sphere import Planet,dot,transport
from simulation import inputs,N,SHAPE,digest
from proof4 import fingerprint,read
from exposure5 import prescribed_wind
from thermo import ZERO
from vertical import LOW
from exchange4 import GALE,STORM


def stats(a):
    if not len(a):
        return None
    return dict(low=float(a.min()),mean=float(a.mean()),median=float(np.median(a)),peak=float(a.max()))


def support(p,q,y,r):
    s=r['seed']
    path=q/'cosine-1'
    m=read(path/f'{s}.json')
    assert m['seed']==s and fingerprint(m)==r['certificate']['origin']
    source=inputs(s)
    assert source['streams']==m['streams'] and source['profileHash']==m['profile']
    with np.load(path/f'{s}-terrain.npz',allow_pickle=False) as t:
        z=t['z'].copy()
    assert digest(z)==m['support']
    with np.load(path/f'{s}-observations.npz',allow_pickle=False) as a:
        v=prescribed_wind(p,m,a)
        precip=a['precip'][8:].sum(0)
        cond=a['condensation'][8:].sum(0)
        conv=a['convective'][8:].sum(0)
        evap=a['evap'][8:].sum(0)
        hum=a['saturation'][8:].mean(0)
    series=Schedule(p,z.reshape(SHAPE),source['wind'],'cosine',1)
    assert series.summary()==m['forcing'] and series.stats==m['flow']
    rho=series.pivotMass/LOW
    q0,info=p.project(rho,v)
    assert np.allclose(info['correction'],m['flow']['correction'],rtol=3e-15,atol=0.)
    i,j=p.i,p.j
    def normal(u):
        return .5*dot(p.normal,transport(p.xyz[i],p.mid,u[i])+transport(p.xyz[j],p.mid,u[j]))
    A=rho.ravel()
    raw=normal(v*A[:,None])
    corrected=q0/p.length/(.5*(A[i]+A[j]))
    before=raw/p.length/(.5*(A[i]+A[j]))
    # No floor on velocity. Separate flow reversals from exactly zero fluxes.
    rev=before*corrected<0
    assert np.allclose(series.flow.rate,np.bincount(np.where(q0>0,i,j),
        abs(q0)/(p.area*A[np.where(q0>0,i,j)]),minlength=N),rtol=2e-14,atol=1.e-17)
    assert np.allclose(p.B@q0,0.,atol=max(1.,np.max(abs(raw)))*1.e-11,rtol=0.)
    def potential(factor):
        c,b,parts,_=series.compact.column(factor,series.dt)
        # Exact necessary condition. Input to Overturn is clipped to capacity by Exchange.
        lim=c.capacity*b
        strength=np.maximum.reduce([lim-trigger for _,trigger,_ in parts])
        return c.p.ravel(),np.where(c.t>=ZERO,strength,-np.inf).ravel()
    pressure,maximum=potential(0.)
    max_delta=0.
    ever=maximum>0
    with np.errstate(over='raise',invalid='raise'):
        for phase in np.r_[series.calendar[1],1.]:
            p2,gap=potential(float(phase))
            assert np.array_equal(p2,pressure)
            max_delta=max(max_delta,float(np.max(np.abs(p2-pressure))))
            ever|=gap>0
    vec=series.lookup.ravel()
    can=ever[vec]
    hpa=pressure[vec]*.01
    assert np.allclose(series.reference.p.ravel()*.01,hpa,rtol=0.,atol=1.e-11)
    assert np.all((conv==0)|can)
    sea=z<=0
    take={'surface':np.ones_like(sea),'sea':sea,'land':~sea,'trace':sea&(precip<1.e-9)}
    if s in PRIOR:
        with np.load(y/'joint'/f'{s}-observations.npz',allow_pickle=False) as a:
            beforeRain=a['precip'][8:].sum(0)
        take['lost']=take['trace']&(beforeRain>=1.e-9)
    rows={}
    for name,k in take.items():
        rows[name]=dict(addresses=int(k.sum()),possible=int((k&can).sum()),
            active=int((k&(conv>0)).sum()),localCondensation=int((k&(cond>0)).sum()),
            evaporation=int((k&(evap>0)).sum()),saturation=stats(hum[k]),
            pressureHpa=stats(hpa[k]),speed=stats(np.linalg.norm(v[k],axis=1)))
    return dict(seed=s,origin=fingerprint(m),clock=series.identity,states=series.n+2,
                support=rows,pressureRangeHpa=max_delta*.01,uniqueColumns=len(pressure),
                weather=dict(gale=GALE,storm=STORM,observedStormHours=m['years'][-1]['warmStormHours'],
                    series='static',modelledEvents=None),
                flux=dict(before=stats(before),after=stats(corrected),faces=len(i),reversed=int(rev.sum()),
                    reversedTransportShare=float(abs(q0[rev]).sum()/abs(q0).sum()),
                    projectedChange=float(np.sqrt(np.mean((corrected-before)**2))),
                    grossSeam=info['grossSeam'],divergence=info['divergence']))


if __name__=='__main__':
    q,y=map(Path,sys.argv[1:3])
    cases=tuple(map(int,sys.argv[3:])) or ALL
    source={r['seed']:r for r in read(HOME/'evidence'/'ten.json')}
    p=Planet()
    print(json.dumps([support(p,q,y,source[s]) for s in cases],indent=1,allow_nan=False))
