"""Whole-sphere controls. Absolute per-address transitions complement the equatorial count."""
from pathlib import Path
import sys
import json
import numpy as np
from lab5 import HOME,PRIOR,BLIND
from proof4 import fingerprint,read,season
from simulation import Planet
from join5 import EVIDENCE,REPEATS

TRACE=1.e-9


def load(stage,s,expected):
    m=read(stage/f'{s}.json')
    assert m['seed']==s and fingerprint(m)==expected
    with np.load(stage/f'{s}-observations.npz',allow_pickle=False) as a:
        data={k:a[k] for k in a.files}
    for i in range(8,12):
        season(m,data,i,m['seasons'][i-1]['end'])
    out={k:data[k][8:].sum(0) for k in ('precip','rain','snowfall','condensation','conversion',
                                        'evap','airDeficit','demand','sublimation','melt')}
    out['saturation']=data['saturation'][8:].mean(0)
    out['temperature']=data['temperature'][8:].mean(0)
    out['coldStock']=data['snow'][11]
    out['coldGain']=out['coldStock']-data['snow'][7]
    assert np.allclose(out['precip'],out['rain']+out['snowfall'],rtol=1e-11,atol=1e-8)
    return out


def totals(v,take):
    x=v['precip']
    return dict(count=int(take.sum()),exact=int(((x==0)&take).sum()),below=int(((x<TRACE)&take).sum()),
            small=int(((x<1)&take).sum()),median=float(np.median(x[take])) if take.any() else None,
            mean={k:float(q[take].mean()) for k,q in v.items()} if take.any() else None)


def measure(a,b,mask):
    old,new=a['precip'],b['precip']
    lost=(old>=TRACE)&(new<TRACE)&mask
    gained=(new>=TRACE)&(old<TRACE)&mask
    diff=new[mask]-old[mask]
    absolute=float(abs(diff).sum())
    base=float(old[mask].sum())
    loss=float(old[lost].sum())
    def profile(k):
        return dict(n=int(k.sum()),prior=float(old[k].sum()),current=float(new[k].sum()),
            oldMedian=float(np.median(old[k])) if k.any() else None,
            oldMax=float(np.max(old[k])) if k.any() else None,
            noCondensate=int(((b['condensation']==0)&k).sum()),
            noDemand=int(((b['airDeficit']==0)&k).sum()),noFlux=int(((b['evap']==0)&k).sum()),
            positiveEvap=int(((b['evap']>=TRACE)&k).sum()),
            newCondensate=float(b['condensation'][k].sum()))
    assert np.isclose(loss+float(old[mask&~lost].sum()),base,rtol=1e-12)
    return dict(lost=profile(lost),gained=profile(gained),priorSum=base,absolute=absolute,
            relativeLoss=loss/base if base else None,relativeL1=absolute/base if base else None,
            totalChange=float(diff.sum()),increment=float(np.maximum(diff,0).sum()),
            decrement=float(np.maximum(-diff,0).sum()))


def probe(p,q,y,s):
    record=REPEATS[s] if s in REPEATS else read(EVIDENCE/f'{s}.json')[0]
    with np.load(q/'cosine-1'/f'{s}-terrain.npz',allow_pickle=False) as src:
        sea=src['z']<=0
    units={'water':sea,'land':~sea}
    for lo,hi in [(0,15),(15,30),(30,45),(45,60),(60,90)]:
        lat=abs(np.degrees(p.lat))
        units[str(lo)]=sea&(lat>=lo)&(lat<(hi if hi<90 else 91))
    assert np.array_equal(sum(v for k,v in units.items() if k.isdigit()),sea.astype(int))
    candidates=[('cosine',q/'cosine-1',record['id'])]
    if s in PRIOR:
        candidates.append(('step',y/'joint',record['previous']))
    if s in REPEATS:
        for mode,receipt,label in [('linear-1','linear-results','linear'),('cosine-2','refine-results','half')]:
            meta=next(r for r in read(HOME/'evidence'/'controls'/(receipt+'.json')) if r['seed']==s)
            assert meta['origin']==record['origin']
            candidates.append((label,q/mode,meta['id']))
    observations={}
    rows={}
    for k,stage,identity in candidates:
        v=load(stage,s,identity)
        observations[k]=v
        rows[k]={h:totals(v,r) for h,r in units.items()}
    paired={}
    for first,last in [('step','cosine'),('cosine','half'),('linear','cosine')]:
        if first not in observations or last not in observations:
            continue
        a,b=[observations[k] for k in (first,last)]
        paired[first+'-'+last]={h:measure(a,b,r) for h,r in units.items()}
    return dict(seed=s,sources={k:ref for k,stage,ref in candidates},summary=rows,changes=paired)


if __name__=='__main__':
    q,y=map(Path,sys.argv[1:3])
    p=Planet()
    cases=tuple(map(int,sys.argv[3:])) or PRIOR+BLIND
    assert len(set(cases))==len(cases)
    print(json.dumps([probe(p,q,y,s) for s in cases],indent=1,allow_nan=False))
