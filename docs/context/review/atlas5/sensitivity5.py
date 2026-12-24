"""Paired physical contrasts before interpretation. Differences are observations, never a gate."""
from pathlib import Path
import sys
import json
import numpy as np
from lab5 import HOME
from proof4 import fingerprint,read
from certified5 import frozen
from simulation import Planet
from pin import digest,DAY
from thermo import ZERO


def change(ref,treatment):
    a=ref.astype(float)
    b=treatment.astype(float)
    assert a.shape==b.shape and np.isfinite(a+b).all()
    diff=abs(b-a)
    denominator=float(abs(a).sum())
    return dict(mae=float(diff.mean()),maximum=float(diff.max()),location=int(diff.argmax()),
                changed=int(np.sum(diff>0)),relative=float(diff.sum()/denominator) if denominator else None)


def season_end(o,time):
    # The seasonal transition is monotone, with the opposite trend in the other hemisphere.
    # Select endpoints by address. Annual means or hemisphere-wide flags would lose inversions.
    mean=o['temperature'][8:]
    trend=mean[2]-mean[0]
    high=time['maxK'][8:]
    low=time['minK'][8:]
    end=np.stack([high[0],np.where(trend>0,high[1],low[1]),high[2],
                  np.where(trend<0,high[3],low[3])])
    assert np.array_equal(high[::2],low[::2])
    ambiguous=(abs(trend)<=4.e-13)&np.any((high>=ZERO)^(low>=ZERO),axis=0)
    if np.any(ambiguous):
        raise ValueError('parcel at phase boundary requires observed endpoint')
    assert np.all((o['open'][8:]==0)|(end>=ZERO))
    return end


def summarize(p,q,record):
    m,x,o,w,_=frozen(p,q,record,clock=True)
    total=lambda name:o[name][8:].sum(0)
    rain=total('precip')
    local=season_end(o,w)
    warm=w['warmSeconds'][8:]/DAY
    dry=x['z']>0
    observed=dict(precip=rain,rain=total('rain'),evap=total('evap'),released=total('melt'),
        retained=o['snow'][-1],flow=total('runoff'),lake=o['lake'][-1],hours=total('rain_hours'),
        peak=o['maxRate'][8:].max(0),warmDays=warm.sum(0),annualAvailability=total('streamDays'),
        lakeDays=total('lakeDays'),snowDays=total('snowDays'),humidity=o['saturation'][8:].mean(0),
        temperature=o['temperature'][8:].mean(0),openSeasons=np.sum(o['open'][8:]>0,axis=0))
    anomaly=o['temperature'][8:]>=ZERO
    summary=dict(mode=m['mode'],id=fingerprint(m),step=m['forcing']['seconds'],onsets=record['events']['rain']['onsets'],
          boundary=record['events']['rain']['seasonBoundaryOnsets'],year3=m['years'][2],mixed=record['mixedDays'],
          snowMeanGain=m['years'][2]['snowMean']-m['years'][1]['snowMean'],
          endpointsWhereMeanFails=int(np.sum(anomaly!=(local>=ZERO))),
          waterClassMismatch=int(np.sum((anomaly!=(local>=ZERO))&~dry)),
          endOpenMisread=int(np.sum(~anomaly&(o['open'][8:]>0))),
          landCellsWithoutWarmDischarge=int(np.sum((total('streamDays')==0)&dry)),
          maxCfl=record['maxCFL'],water=record['worst'],component=record['channel'],
          aridTropicalWater=record['dry'],eventSource=m['events'],windows=m['windows'],
          numerical=digest(*observed.values()))
    return m,observed,summary


def contrasts(p,q,records):
    items={}
    modes={}
    summaries=[]
    for r in records:
        m,fields,stats=summarize(p,q,r)
        assert m['mode'] not in items
        items[m['mode']]=fields
        modes[m['mode']]=m
        summaries.append(stats)
    basic=modes['cosine-1']
    keys=('staticHash','streams','mesh','W','geology','support','regional','centres','profile')
    assert set(items)=={'legacy-1','cosine-1','cosine-2','linear-1'}
    for m in modes.values():
        assert all(m[k]==basic[k] for k in keys)
        assert basic['seasons'][0]['start']==m['seasons'][0]['start']
        if m['steps']==basic['steps']:
            assert m['seasons'][0]==basic['seasons'][0]
        assert m['forcing']['windAddresses']==basic['forcing']['windAddresses']
        assert np.allclose(m['forcing']['seasonalMean'],[0.,.5,1.,.5],rtol=0.,atol=3e-15)
    assert modes['cosine-2']['steps']==2*basic['steps']
    contrasts={}
    for title,ref,test in [('stepToSmooth','legacy-1','cosine-1'),
                           ('alternativeShape','cosine-1','linear-1'),('halfStep','cosine-1','cosine-2')]:
        contrasts[title]={k:change(items[ref][k],items[test][k]) for k in items[ref]}
    return dict(seed=basic['seed'],fixed=fingerprint({key:basic[key] for key in keys}),
                modes=summaries,changes=contrasts)


if __name__=='__main__':
    q=Path(sys.argv[1])
    p=Planet()
    base=HOME/'evidence/controls'
    files=[base/f'{prefix}-{n}.json' for prefix in ('legacy','primary') for n in ('first','second')]
    records=[v for f in files+list(map(Path,sys.argv[2:])) for v in read(f)]
    groups={}
    for r in records:
        groups.setdefault(r['seed'],[]).append(r)
    result=[contrasts(p,q,v) for v in groups.values()]
    print(json.dumps(result,allow_nan=False,indent=1))
