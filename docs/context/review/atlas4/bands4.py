"""Provisional Phase 1 interpretation, separately versioned from the observations and their generator."""
import json
import subprocess
import numpy as np
from settings import HERE
from pin import KM,DAY,SHAPE,digest
from sphere import N
from thermo import PROFILES
from fresh4 import ratio,sample
from proof4 import fingerprint

REV='atlas4-band-experiment-1'
TROPIC=PROFILES['t']['K'][0]
COLD=PROFILES['sw']['K'][0]
SWING=PROFILES['ss']['K'][0]-COLD


def annual(q):
    if q.shape!=(12,N) or np.any(q<0) or not np.isfinite(q).all():
        raise ValueError('incomplete annual regime')
    years=q.reshape(3,4,N)
    fractions=ratio(years,np.broadcast_to(years.sum(1,keepdims=True),years.shape))
    overlap=np.minimum(fractions[1:],fractions[:-1]).sum(1)
    # Equivalent total variation form prevents 1+ulp for identical profiles.
    repeat=1-.5*np.abs(np.diff(fractions,axis=0)).sum(1)
    assert np.allclose(repeat,overlap,rtol=0.,atol=8*np.finfo(float).eps,equal_nan=True)
    repeat=np.maximum(0.,repeat)
    concentration=np.abs(fractions-.25).sum(1)/1.5
    return repeat,concentration


def inputs(p,x,o):
    # Saturation archived by the physical owner is a time mean, not a season-end stock.
    T=o['temperature'][8:]
    t=(T.mean(0)-COLD)/(TROPIC-COLD)
    s=np.ptp(T,axis=0)/SWING
    if np.any((T<=0)|~np.isfinite(T)):
        raise ValueError('invalid thermal input')
    q=o['saturation'][8:].mean(0)
    if np.any((q<0)|(q>1+1e-10)) or not np.isfinite(q).all():
        raise ValueError('unsupported saturation')
    demand=o['demand'][8:].sum(0)
    evap=o['evap'][8:].sum(0)
    exposed=ratio(evap,demand)
    # No warm liquid opportunity means the liquid source was shut. The
    # evaporative *ratio* and deficiency remain missing there, not a zero.
    gate=demand>0
    assert (evap[~gate]==0).all()
    liquid=np.where(gate,exposed,0.)
    heat=1-(abs(p.lat)/(np.pi*.5))**1.18
    wet=.72*q+.16*liquid+.12*heat*(q+liquid>0)
    assert np.all((wet>=0)&(wet<=1+1e-10))
    repeat,concentration=annual(o['precip'])
    dry=(x['z']>0)&~o['inundated'][8:].any(0)
    deficit=np.where(dry,1-exposed,np.nan)
    return dict(temperature=np.clip(t,0,1),seasonality=np.clip(s,0,1),humidity=wet.clip(0,1),
            warmth=heat,local=liquid,saturation=q,sourceRatio=exposed,deficit=deficit,
            quarterly=o['precip'][8:],repeat=repeat,concentration=concentration,
            low=int((t<0).sum()),high=int((t>1).sum()),swingClipped=int((s>1).sum()),
            dry=dry,summer=np.where(s>1.e-12,T.argmax(axis=0),-1))


def classes(w,sea):
    rep=w['repeat'][1].astype(object)
    rep[~np.isfinite(w['repeat'][1])]=None
    data=list(zip(w['temperature'].tolist(),w['humidity'].tolist(),w['seasonality'].tolist(),
                  sea.tolist(),rep.tolist(),strict=True))
    r=json.loads(subprocess.check_output(['node',HERE/'bands4.cjs'],
          input=json.dumps(data,allow_nan=False,separators=(',',':')).encode()))
    codes=np.array(r['index'])
    assert codes.shape==(N,) and np.min(codes)==0 and np.max(codes)+1==len(r['descriptors'])
    return codes,r['descriptors'],r['source']


def profile(w,idx):
    # Source regions can have a mix of positive water years and missing annual ratios.
    return dict(temperatureBias=float(w['temperature'][idx].mean()),
            humidityBias=float(w['humidity'][idx].mean()),
            seasonalityBias=float(w['seasonality'][idx].mean()))


def summary(w):
    g=w['dry']
    repeat=w['repeat']
    a=w['humidity']
    return dict(version=REV,refsK=[COLD,TROPIC,SWING],shortwaveUnavailable=True,
        colder=w['low'],hotter=w['high'],excessSwing=w['swingClipped'],local=sample(w['sourceRatio']),
        saturation=sample(w['saturation']),annualLiquidDeficit=sample(w['deficit'][g]),
        precipConcentration=sample(w['concentration'][2]),
        repeat=[sample(v) for v in repeat],
        noActiveLiquid=int(np.sum(~np.isfinite(w['sourceRatio']))),
        bias=sample(a),withoutTransport=sample(a-.72*w['saturation']),
        withoutLocal=sample(a-.16*w['local']),withoutLatitude=sample(
          a-.12*w['warmth']*((w['saturation']+w['local'])>0)),
        temporal=digest(w['repeat'],w['concentration'],w['quarterly']),
        spatial=digest(w['humidity'],w['temperature'],w['seasonality'],w['deficit']))
