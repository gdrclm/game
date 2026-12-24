"""Time-resolved access at the macro address. No inferred potability, yield or travel score."""
import json
from pathlib import Path
import sys
import numpy as np
from lab5 import HOME
from ledger5 import NAMES,decode,content
from replay5 import receipt
from certified5 import frozen
from walk5 import Walk
from proof4 import fingerprint,read
from simulation import save,emit,DAY,Planet,N
from fresh4 import network,measure,participation,sample

ZERO_MASK=np.zeros(N,bool)
SERIES=('dry','local','movement','direct','near','network','newLocal','newPath')
DISTANCE=('network','newPath')


def sources(dry,row):
    warm,flood,sea,lake,flow,new=row
    if row.shape!=(len(NAMES),N) or row.dtype!=bool or dry.dtype!=bool or dry.shape!=(N,):
        raise ValueError('incompatible clock geometry')
    if np.any((flood&~dry)|(sea&dry)|(flow&~dry)|(new&~flow)|(flow&~warm)|
              (lake^(warm&flood))|(sea&~warm)):
        raise ValueError('source support')
    clear=dry&~flood
    return clear,flow&clear,new&clear,lake


class Search:
    """Remember only the last identical query. The physical clock never skips a step."""
    def __init__(self,p):
        self.p=p
        self.walk=Walk(p)
        self.cache={}
        self.evals={key:0 for key in DISTANCE}
        self.checked=0
        self.error=0.

    def query(self,name,clear,source,lake,control):
        key=np.packbits(np.stack([clear,source,lake])).tobytes()
        if name not in self.cache or self.cache[name][0]!=key:
            d=self.walk.distance(clear,source,lake)
            self.cache[name]=key,d
            self.evals[name]+=1
        else:
            d=self.cache[name][1]
        if control:
            ref,origin=network(self.p,source,lake,clear)
            valid=np.isfinite(ref)
            assert np.array_equal(valid,np.isfinite(d))
            error=float(np.max(abs(d[valid]-ref[valid]),initial=0))
            assert error<=1.e-8 and np.all(d[valid]>=0)
            self.error=max(self.error,error)
            self.checked+=1
        return d

    def step(self,dry,row,control):
        clear,stream,new,lake=sources(dry,row)
        km=self.query('network',clear,stream,lake,control)
        fresh=self.query('newPath',clear,new,ZERO_MASK,control)
        bank=clear&np.any(lake[self.p.neighbors],axis=1)
        local=bank|stream
        connected=np.isfinite(km)
        recent=np.isfinite(fresh)
        if np.any((local&~connected)|(recent&~connected)|(new&~recent)|(km>fresh)|
                  ((km==0)^stream)|((fresh==0)^new)):
            raise ValueError('access ordering')
        obs=(clear,local,stream,bank,connected&~local,connected,new,recent)
        return obs,(km,fresh)


def observe(p,dry,tick,n):
    if tick.shape!=(4*n,len(NAMES),N//8) or tick.dtype!=np.uint8:
        raise ValueError('exposure window')
    search=Search(p)
    counts={k:np.zeros((4,N),dtype=np.int32) for k in SERIES}
    distances={k:np.zeros((4,N)) for k in DISTANCE}
    for start in range(0,len(tick),32):
        steps=decode(tick[start:start+32])
        for offset,row in enumerate(steps):
            season,j=divmod(start+offset,n)
            measurements,length=search.step(dry,row,j in (0,n//2,n-1))
            for key,field in zip(SERIES,measurements,strict=True):
                counts[key][season]+=field
            for key,d in zip(DISTANCE,length,strict=True):
                distances[key][season]+=np.where(np.isfinite(d),d,0.)
    assert np.array_equal(counts['local']+counts['near'],counts['network'])
    for k in DISTANCE:
        np.divide(distances[k],counts[k],out=distances[k],where=counts[k]>0)
        distances[k][counts[k]==0]=np.inf
    return counts,distances,dict(shortestPaths=search.evals,reference=search.checked,maxErrorKm=search.error)


def time_counts(counts,first,n):
    # The first outflow is a direct reading of the season's initial stream stock.
    # A proof of later replenishment is impossible on that step by construction.
    if n<2 or first.shape!=counts['movement'].shape or np.any(first>counts['movement']):
        raise ValueError('initial discharge')
    if np.any(counts['newLocal']>counts['movement']-first) or np.any(counts['newPath']>n-1):
        raise ValueError('unobservable renewal')
    rows={}
    for k,v in counts.items():
        new=k in ('newLocal','newPath')
        rows[k]=dict(any=(v>0).sum(1).tolist(),perennial=None if new else int((v==n).all(0).sum()),
            observableStepsPerSeason=n-int(new),fullObserved=int((v==n-int(new)).all(0).sum()),
            ticks=int(v.sum()),everySeason=int((v>0).all(0).sum()))
    moving=counts['movement']-first
    return dict(counts=rows,initialMoving=int(first.sum()),
        windowsOnlyInitial=int(((moving==0)&first).sum()),
        testedPositiveWithoutProof=int(np.sum((moving>0)&(counts['newLocal']==0))),
        laterMovingWithoutProof=int((moving-counts['newLocal']).sum()))


def report(p,q,record,repeat=False):
    m,x,o,w,_=frozen(p,q,record)
    seed=m['seed']
    stage=(q/'repeat' if repeat else q)/m['mode']
    proof,ledger=receipt(stage/str(seed),m,o,w)
    old,previous=measure(p,x,o,m)
    n=m['steps']
    dry=x['z']>0
    counts,distances,checks=observe(p,dry,ledger['tick'],n)
    assert np.array_equal(counts['newLocal']>0,ledger['warmDryRenewed']>0)
    assert np.array_equal(counts['movement']>0,ledger['warmDryOut']>0)
    old_access=np.isfinite(old['seasonal'])
    actual=counts['network']>0
    complete=counts['network']==n
    assert np.all(~np.isfinite(old['allDays'])|complete.all(0))
    observed=np.isfinite(old['seasonal'])&actual
    err=sample(abs(old['seasonal'][observed]-distances['network'][observed]))
    # Quantities are per outlet address. Do not count consecutive donor transfers as a supply total.
    exits=(x['down']>=0)&~dry[x['down']]
    annually=ledger['out'].sum(0)
    fresh=ledger['renewed'].sum(0)
    assert np.array_equal(annually[exits],o['terminal'][8:].sum(0)[exits])
    qout=annually[exits].sum()
    assert fresh[exits].sum()<=qout
    old_source=(o['streamDays'][8:]>0)&dry[None,:]&(o['lake'][8:]==0)
    rates={k:sample((ledger[k][ledger[k]>0]*p.area)/(90*DAY))
           for k in ('out','renewed','warmDryOut','warmDryRenewed')}
    store={**counts,**{k+'Km':v for k,v in distances.items()},
           'effectiveFraction':old['duty'],'legacyKm':old['seasonal'],
           'warmDryKgM2':ledger['warmDryOut'],'supportedKgM2':ledger['warmDryRenewed']}
    first=decode(ledger['tick'][::n])
    assert not first[:,5].any()
    moving=first[:,4]&~first[:,1]&dry
    time=time_counts(counts,moving,n)
    assert time['initialMoving']+time['laterMovingWithoutProof']==int((counts['movement']-counts['newLocal']).sum())
    summary=dict(seed=seed,mode=m['mode'],source=fingerprint(m),clock=fingerprint(proof),
             fields=content(store),checks=checks,subnormal=proof['subnormal'],n=n,
             totalLand=int(dry.sum()),windows=[int(v) for v in dry.sum()*np.ones(4)],
             **time,
             annualExitKg=float(qout*p.area),renewalAtExitsKg=float(fresh[exits].sum()*p.area),
             seasonalRatesKgS=rates,motionWithoutProof=int(np.sum((counts['movement']>0)&(counts['newLocal']==0))),
             movingTicksWithoutProof=int((counts['movement']-counts['newLocal']).sum()),
             streamWindowOnly=int(np.sum(old_source&(counts['movement']==0))),
             accessWindowOnly=int(np.sum(old_access&~actual)),accessSameStepOnly=int(np.sum(~old_access&actual)),
             allSeasonWindows=int(old_access.all(0).sum()),permanentPath=int(np.isfinite(old['allDays']).sum()),
             formerlyAnyNowPart=int(np.sum(old_access&actual&~complete)),distanceChangeKm=err,
             distanceStatistics={k:sample(v) for k,v in distances.items()},
             effectiveFlow=previous['dischargeDuty'],deliveryOrPotability=None)
    dest=q/'access'/m['mode']
    dest.mkdir(parents=True,exist_ok=True)
    save(dest/f'{seed}.npz',**store)
    emit(dest/f'{seed}.json',summary)
    return summary


if __name__=='__main__':
    q=Path(sys.argv[1])
    p=Planet()
    rep={'repeat':True,'fresh':False}[sys.argv[2]]
    for file in sys.argv[3:]:
        for r in read(Path(file)):
            result=report(p,q,r,rep)
            print(result['seed'],result['checks'],result['counts']['network'],flush=True)
