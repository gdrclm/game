"""Separate a repeated upper bound from energy associated with actual convective mass transfer."""
from pathlib import Path
import sys
import json
import numpy as np
from marine_tests import samples,constructor,Still
from convective import LV
from physical_access import E,read,content,unpack,states,fingerprint
from simulation import season_signature,SHAPE,DAY

VERSION='lab-parcel-sampling-1'


def view(sample_sum,converted,n):
    if (type(n) is not int or n<1 or converted.shape!=sample_sum.shape or
         not np.isfinite(sample_sum+converted).all() or np.any(converted<0) or
         np.any(sample_sum<0) or np.any(converted*LV>sample_sum+1.e-7)):
        raise ValueError('invalid convective ledger')
    # One observation every dt. The first is a stock sampled before removal.
    # The second is the latent equivalent of the material actually removed.
    return dict(meanPotentialJm2=sample_sum/n,convertedJm2=converted*LV)


def control():
    d=samples(3.)
    reports=[]
    baseline=None
    for n in (1,2,4,8):
        dt=21600./n
        c,b,parts,mass=d.column(.5,dt)
        op=constructor(c,b,dt,parts,'coupled')
        # Restore the same saturated state before each observation. External
        # replacement is explicit and charged once for each measured loss.
        stock=op.lo+op.hi
        zero=np.zeros_like(stock)
        share=parts[0][-1]
        assert all(np.array_equal(p[-1],share) for p in parts)
        replacement=zero.copy()
        for _ in range(n):
            x,y,taken,j=op.advance(Still(),op.lo,op.hi,zero)
            assert not np.any(taken) and np.allclose(x+y+j,stock,atol=1.e-12,rtol=0.)
            replacement+=j
        obs=view(op.energy,op.amount,n)
        a=obs['meanPotentialJm2']
        if baseline is None:
            baseline=a
        assert np.allclose(a,baseline,atol=1.e-7,rtol=1.e-14)
        assert np.allclose(obs['convertedJm2'],share*op.energy,atol=1.e-7,rtol=1.e-13)
        assert np.allclose(op.amount,replacement,atol=1.e-12,rtol=0.)
        reports.append(dict(n=n,samples=float(op.energy.mean()),stock=float(a.mean()),
                    flow=float(obs['convertedJm2'].mean()),refill=float(replacement.mean())))
    bad=[]
    for name,args in dict(empty=(zero,zero,0),shape=(zero,zero[:1],1),negative=(zero,-stock,1),
                          excess=(zero,stock,1),nonfinite=(stock*np.nan,zero,1)).items():
        try:
            view(*args)
        except ValueError:
            bad.append(name)
        else:
            raise RuntimeError(name)
    return dict(observed=reports,negative=bad)


def inspect(out,row):
    s=row['seed']
    path=out/row['mode']
    m=read(path/f'{s}.json')
    obs=unpack(path/f'{s}-observations.npz')
    assert fingerprint(m)==row['origin'] and m['steps']==row['steps']
    for k in range(8,12):
        assert season_signature({f:v[k].reshape(SHAPE) for f,v in obs.items()})==m['seasons'][k]['source']
    fields=view(obs['availableEnergy'][8:],obs['convective'][8:],row['steps'])
    return dict(origin=row['origin'],seed=s,n=row['steps'],dt=90*DAY/row['steps'],
        observations=content(fields),sampleTotal=float(obs['availableEnergy'][8:].sum(0).mean()),
        stock=float(fields['meanPotentialJm2'].mean(0).mean()),
        actual=float(fields['convertedJm2'].sum(0).mean())),fields


def verify(out):
    stats=[]
    obs=[]
    for r in states()[:3]+read(E/'marine-column.json'):
        a,b=inspect(out,r)
        stats.append(a)
        obs.append(b)
    def pair(i,j):
        assert stats[j]['n']==2*stats[i]['n'] and stats[j]['seed']==stats[i]['seed']
        def relative(k):
            a,b=obs[i][k],obs[j][k]
            return float(abs(b-a).sum()/a.sum())
        return dict(pair=[i,j],ratios={k:stats[j][k]/stats[i][k] for k in ('sampleTotal','stock','actual')},
                fractionalL1={k:relative(k) for k in obs[i]})
    return dict(version=VERSION,calibration=control(),records=stats,refinement=[pair(0,2),pair(3,7)])


if __name__=='__main__':
    print(json.dumps(verify(Path(sys.argv[1])),indent=1,allow_nan=False))
