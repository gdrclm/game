"""Fast read-only consumer of a manifest already replayed by verify5."""
import numpy as np
from lab5 import VERSION
from proof4 import read,unpack,fingerprint,season,events,mass
from simulation import season_signature,N,SHAPE,yearly
from pin import digest


def frozen(p,q,record,*,clock=False):
    s=record['seed']
    mode=record['mode']
    if (type(s)!=int or not 0<=s<2**32 or
            mode not in {f'{method}-{step}' for method in ('cosine','linear','legacy') for step in (1,2,4)}):
        raise ValueError('unsupported physical selection')
    base=q/mode
    m=read(base/f'{s}.json')
    if not (record['id']==fingerprint(m) and record['version']==m['version']==VERSION and
            m['seed']==s and m['mode']==mode and m['mesh']==p.hash and m['area']==p.area and
            m['staticHash']==record['origin'] and m['forcing']==record['clock']):
        raise ValueError('uncertified input')
    x,o,w=[unpack(base/f'{s}-{suffix}.npz') for suffix in ('terrain','observations','timing')]
    if not (season_signature(x)==m['staticHash'] and digest(x['z'])==m['support'] and
            digest(x['fineIds'],x['fineZ'])==m['regional'] and season_signature(w)==m['windows'] and
            all(v.shape==(12,N) and np.isfinite(v).all() for v in [*o.values(),*w.values()])):
        raise ValueError('incompatible physical data')
    head=record['initial']
    series=[]
    for j in range(12):
        series.append(season(m,o,j,head))
        head=m['seasons'][j]['end']
    mass(o)
    if [yearly(p,series,x['z'].reshape(SHAPE),year) for year in (1,2,3)]!=m['years']:
        raise ValueError('inconsistent annual data')
    bits=None
    if clock:
        bits=unpack(base/f'{s}-weather.npz')['events']
        if events(m,o,bits)!=record['events']:
            raise ValueError('event identity')
    return m,x,o,w,bits
