"""Regression for a real failed heat check, with no change of the 1e-6 J/m² test."""
import sys
import json
from pathlib import Path
import numpy as np
from settings import ROOTS
from proof4 import fingerprint, unpack, read, season_signature, N
from hydro4 import kahan
from pin import SHAPE


def demonstrate():
    a,b=np.zeros(1),np.zeros(1)
    terms=[1e8]+[1.e-9]*2000
    plain=0.
    for v in terms:
        plain+=v
        kahan(a,b,v)
    assert a[0]==float(np.longdouble('100000000.000002')) and a[0]!=plain


def compare(raw,current,s):
    j,k=(read(t/f'{s}.json') for t in (raw,current))
    assert k['heatAccumulator']=='Kahan' and 'heatAccumulator' not in j
    for field in j.keys()-{'seasons'}:
        assert j[field]==k[field],(s,field)
    for left,right in zip(j['seasons'],k['seasons'],strict=True):
        assert all(left[key]==right[key] for key in left.keys()-{'means','source'})
        assert all(left['means'][name]==right['means'][name] for name in
                   left['means'].keys()-{'heatUsed','sensible'})
    for suffix in ('weather','terrain'):
        fname=f'{s}-{suffix}.npz'
        assert (raw/fname).read_bytes()==(current/fname).read_bytes()
    legacy,now=(unpack(t/f'{s}-observations.npz') for t in (raw,current))
    fixed=legacy.keys()-{'heatUsed','sensible'}
    assert sorted(legacy)==sorted(now)
    assert all(np.array_equal(legacy[key],now[key]) for key in fixed)
    for out,raw_arrays in ((j,legacy),(k,now)):
        for idx,r in enumerate(out['seasons']):
            assert season_signature({field:v[idx].reshape(SHAPE) for field,v in raw_arrays.items()})==r['source']
    def quantify(fields):
        e=fields['heatUsed']-fields['sensible']
        season,cell=np.unravel_index(e.argmax(),e.shape)
        supply=float(fields['sensible'][season,cell])
        return dict(error=float(e.max()),at=[int(season),int(cell)],joules=supply,
                    relative=float(e.max()/supply) if supply else 0.,fail=int(np.sum(e>1.e-6)))
    result=dict(seed=s,legacy=fingerprint(j),new=fingerprint(k),independent=len(fixed),
                legacyCheck=quantify(legacy),check=quantify(now))
    assert result['check']['fail']==0
    return result


if __name__=='__main__':
    demonstrate()
    a,b=map(Path,sys.argv[1:3])
    rows=[compare(a,b,seed) for seed in ROOTS]
    assert sum(r['legacyCheck']['fail'] for r in rows)==4
    print(json.dumps(rows,allow_nan=False,indent=1))
