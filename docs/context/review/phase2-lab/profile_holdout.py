"""A one-sided marine trial with a fixed terrestrial baseline, registered before reading 2016."""
from pathlib import Path
import numpy as np
import json
import sys
from profile_data import obtain,setup,YEARS,FRESH,RESERVED,HOLDOUT,TRAIN
from profile_surface import SOURCE,E,read,sha,score,extract
from profile_exchange import analytical

FIXED=E/'profile-marine.json'
EXT=E/'profile-test-2016.json'
REGISTERED='d9bf3b27e83551742a7fc0838967ac55e59abdfc83b722d59da4ac594e2d0599'


def pinned():
    data=read(FIXED)
    orig=read(SOURCE)['calibration']
    moment=(orig['rhs'][1]-orig['normal'][1][0])/orig['normal'][1][1]
    if (sha(FIXED.read_bytes())!=REGISTERED or data['training']!=sha(SOURCE.read_bytes())
        or data['calibration']!={'land':1.,'sea':moment} or not 0<moment<1):
        raise ValueError('incompatible development partition')
    return data


def lock(out):
    data=read(SOURCE)
    original=data['calibration']
    assert all(v['land']['measured']['rmse']>v['land']['equal']['rmse'] for v in data['scores'].values())
    # Fix land k=1 in the measured coupled normal equations, which leaves one marine moment.
    coef=dict(land=1.,sea=(original['rhs'][1]-original['normal'][1][0])/original['normal'][1][1])
    get=setup(out)
    table={}
    for part,years in [('development',TRAIN),('sector',TRAIN),('held',[HOLDOUT])]:
        cases,d=extract(get,part,years)
        assert cases==[v for v in read(E/'profile-ratio.json')['inputs'] if v['part']==part]
        scores=score(d,coef)
        verify(scores)
        table[part]=scores
        del d
    return dict(training=sha(SOURCE.read_bytes()),calibration=coef,checks=analytical(),scores=table)


def verify(scores):
    for k in ('all','sea','coast','warm','cold','sea-warm','sea-cold'):
        r=scores[k]
        assert r['measured']['rmse']<r['equal']['rmse'] and r['measured']['mae']<r['equal']['mae']
    for k in ('land','land-warm','land-cold'):
        for method in ('rmse','bias','mae','fraction'):
            a,b=[scores[k][q][method] for q in ('measured','equal')]
            assert abs(a-b)<1.e-12


def main(out,enroll):
    old=pinned()
    obtain(out,years=(FRESH,),file=RESERVED,first=enroll)
    get=setup(out,years=(FRESH,),file=RESERVED)
    cases,d=extract(get,'held',[FRESH])
    scores=score(d,old['calibration'])
    return dict(untouchedYear=FRESH,cases=cases,fixed=sha(FIXED.read_bytes()),source=sha(RESERVED.read_bytes()),
                scores=scores)


def accepted():
    fixed=pinned()
    ext=read(EXT)
    assert ext['fixed']==sha(FIXED.read_bytes()) and ext['source']==sha(RESERVED.read_bytes())
    assert fixed['training']==sha(SOURCE.read_bytes()) and ext['untouchedYear']==FRESH
    for v in (*fixed['scores'].values(),ext['scores']):
        verify(v)
    return fixed['calibration']


if __name__=='__main__':
    out=Path(sys.argv[1])
    data=lock(out) if '--lock' in sys.argv else main(out,'--enroll' in sys.argv)
    print(json.dumps(data,indent=1,allow_nan=False))
