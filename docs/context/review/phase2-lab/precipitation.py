"""Independent 360-day, area-based comparison of an existing water budget and ERA5."""
from pathlib import Path
import json
import sys
import numpy as np
from roots import ALL,snapshot
from sphere import Planet
from pin import SHAPE,KM

PCTS=(.01,.1,.25,.5,.75,.9,.99,.999)


def weighted(values,mass):
    v=values.ravel()
    w=np.broadcast_to(mass,values.shape).ravel()
    if not (np.isfinite(w).all() and np.isfinite(v).all() and w.min()>0 and v.min()>=0 and v.max()>0):
        raise ValueError('unsupported precipitation')
    order=np.argsort(v,kind='stable')
    x=v[order]
    area=w[order]/w.sum()
    cum=np.cumsum(area)
    quant=x[np.searchsorted(cum,PCTS)]
    # Fractionally allocate the terminal pixel for an exact 1% area.
    top=np.clip(cum-.99,0,area)
    assert abs(top.sum()-.01)<1.e-10
    mean=float(x@area)
    rain=x*area
    below=np.cumsum(rain)/mean
    return dict(mean=mean,peak=float(x[-1]),minimum=float(x[0]),quantiles=quant.tolist(),
        fractionInTopPercent=float((x@top)/mean),areaToHalfMass=float(1.-np.interp(.5,np.r_[0.,below],np.r_[0.,cum])))


def coarse(field,area,mask,factor):
    if field.shape!=area.shape or field.shape!=mask.shape or not all(n%factor==0 for n in field.shape):
        raise ValueError('size or support')
    def aggregate(x):
        return x.reshape(field.shape[0]//factor,factor,field.shape[1]//factor,factor).sum((1,3))
    weights=aggregate(area)
    total=aggregate(field*area)
    avg=total/weights
    assert np.isclose((avg*weights).sum(),np.sum(field*area),atol=0.,rtol=3e-15)
    a=aggregate(area*mask)/weights
    # Verify both signs geometrically. Avoid classifying a near-zero land fraction as pure sea.
    mixed=(aggregate(area*(mask>0))>0)&(aggregate(area*(mask<1))>0)
    assert ((a>=0)&(a<=1+3.e-7)).all()
    return dict(stats=weighted(avg,weights),mixedArea=float(np.sum(weights[mixed])/weights.sum()),
                peakMixed=bool(mixed.ravel()[avg.argmax()]))


def earth(root,year):
    with np.load(root/f'blocks-{year}.npz',allow_pickle=False) as base:
        land=base['sea']
        pr=base['annualPrecipKgM2']
        lat=base['lat']
        assert np.isfinite(land).all()
    area=np.broadcast_to(np.cos(np.deg2rad(lat)),pr.shape)
    return dict(year=year,native=coarse(pr,area,land,1),paired=coarse(pr,area,land,2))


def world(p,q,s):
    from roots import CONFIRMED
    m,x,o,w=snapshot(p,q,s)
    z=x['z']
    def sum3(name):
        return o[name][8:].sum(0)
    pr=sum3('precip')
    evap=sum3('evap')+sum3('sublimation')
    snow=o['snow'][-1]-o['snow'][7]
    recharged=sum3('snowfall')-sum3('melt')-sum3('sublimation')
    assert np.allclose(snow,recharged,rtol=1.e-9,atol=2.e-8)
    def air(k):
        stocks=m['seasons'][k]['stocks']
        return sum(stocks[j] for j in ('vapor','upper','cloud','falling'))
    change=air(-1)-air(7)
    residual=change+float((pr-evap).mean())
    assert abs(residual)<1.e-8
    # Narrowest previous candidate: no circulation claim from P-E at an individual address.
    peak=int(pr.argmax())
    def extreme(cell):
        return dict(cell=int(cell),elevationKm=float(z[cell]*KM),latitudeDeg=float(np.rad2deg(p.lat[cell])),
            precipitation=float(pr[cell]),net=float(pr[cell]-evap[cell]),snowDelta=float(snow[cell]),
            convective=float(sum3('convective')[cell]),condensed=float(sum3('condensation')[cell]),
            snowfall=float(sum3('snowfall')[cell]),annualWindRange=float(np.ptp(o['windSpeed'][8:,cell])),
            quarters=o['precip'][8:,cell].tolist(),temperatureK=o['temperature'][8:,cell].tolist(),
            seam=bool(cell in p.i[p.seam] or cell in p.j[p.seam]))
    area=np.full(SHAPE,p.area)
    sea=(z<=0).reshape(SHAPE)
    sample=pr.reshape(SHAPE)
    return dict(seed=s,origin=CONFIRMED[s]['origin'],native=coarse(sample,area,sea,1),
                paired=coarse(sample,area,sea,2),large=coarse(sample,area,sea,4),peak=extreme(peak),
                storagePeak=extreme(snow.argmax()),airResidual=residual,airChange=change,exchange=float(evap.mean()),
                snowChange=float(snow.mean()),solidBalanceResidual=float(np.max(abs(snow-recharged))),
                allSnow=float(sum3('snowfall').mean()),melt=float(sum3('melt').mean()),
                sublimation=float(sum3('sublimation').mean()),noWindVariation=bool((np.ptp(o['windSpeed'][8:],axis=0)==0).all()),
                seamFraction=float(np.isin(np.arange(len(z)),np.r_[p.i[p.seam],p.j[p.seam]]).mean()))


def test():
    f=np.array([[0.,2.],[1.,1.]])
    one=coarse(f,np.ones_like(f),f>0,1)
    two=coarse(f,np.ones_like(f),f>0,2)
    assert np.isclose(one['stats']['fractionInTopPercent'],.02)
    assert two['mixedArea']==1 and two['peakMixed']
    assert two['stats']['mean']==one['stats']['mean']==1.
    assert two['stats']['areaToHalfMass']==.5
    for v in (f*-1,np.zeros_like(f),f*np.nan):
        try:
            weighted(v,np.ones_like(f))
        except ValueError:
            continue
        raise AssertionError('unsupported rain')


if __name__=='__main__':
    test()
    q,root=map(Path,sys.argv[1:3])
    p=Planet()
    print(json.dumps(dict(percentiles=PCTS,earth=[earth(root,y) for y in (2019,2020,2021)],
        worlds=[world(p,q,s) for s in ALL]),indent=1,allow_nan=False))
