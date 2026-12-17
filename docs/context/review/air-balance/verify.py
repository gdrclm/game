"""Reconcile all physical runs independently of the strict game handoff."""
from pathlib import Path
import numpy as np
import sys,json
from carrier import HERE,digest
from worlds import PAIRS


def read(f):
    return json.loads(f.read_bytes())


def check(t,seed):
    name=f'{seed}.json'
    row=read(t/'wall'/name)
    half=read(t/'half'/name)
    seam=read(t/'seam'/name)
    assert row==read(t/'replay'/name)
    assert row['steps']==seam['steps']==half['steps']/2
    assert row['meta']==half['meta']
    for case in (row,half,seam):
        assert case['info']==row['info'] and case['initial']==row['initial']
        assert case['air']['hash']==row['air']['hash']
        assert case['air']['relativeBound']<1e-10
        assert len(case['history'])==12
        assert case['history'][0]['start']==row['initial']
        assert all(x['end']==y['start'] for x,y in zip(case['history'],case['history'][1:]))
        assert all(max(x['waterError'],abs(x['residual']),abs(x['vaporError']))<1e-9 for x in case['history'])
    with np.load(t/'wall'/f'{seed}.npz') as a,np.load(t/'replay'/f'{seed}.npz') as b:
        assert a.files==b.files and all(np.array_equal(a[k],b[k],equal_nan=True) for k in a)
        frozen=~a['valid']
        assert np.array_equal(frozen,a['demand']==0)
        assert np.array_equal(frozen,np.isnan(a['ratio']))
        assert not np.any(a['melt'][frozen])
        assert all(not np.any(a[f'liquid{j}'][frozen]) for j in range(4))
        m=a['z']>0
        first=frozen&(a['precip']>0)
        assert not (frozen&~m).any()
        assert np.allclose(a['snow'][frozen]-a['snow1_3'][frozen],a['precip'][frozen],
                           rtol=1e-10,atol=1e-9)
        return dict(seed=seed,maskHash=digest(a['valid']),noDemand=int(frozen.sum()),
            noDemandWithPrecip=int(first.sum()),noDemandBelow1=int((first&(a['precip']<1)).sum()),
            coldMeanP=float(a['precip'][frozen].mean()),coldMeanRH=float(a['rh'][frozen].mean()),
            exposure=read(t/'replay'/f'{seed}-exposure.json'),
            receiver=read(t/'replay'/f'{seed}-receiver.json'))


if __name__=='__main__':
    print(json.dumps([check(Path(sys.argv[1]),p['integrated']['seed']) for p in PAIRS],indent=1))
