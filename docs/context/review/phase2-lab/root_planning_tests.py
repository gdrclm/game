"""Read-only planning witnesses from G8. No ranking is used to generate or admit a world."""
import argparse
from collections import Counter
import json
from pathlib import Path
import numpy as np
from root_detail import Detail,S,CLOCK
from root_grid import across


def only(row,keys):
    return {k:row[k] for k in keys.split()}


def winner(items,measure):
    return max(sorted(items),key=measure,default=None)


def addresses(d,k):
    kinds=('climateBands:band_','reliefRegions:relief_','riverBasins:drain_')
    tags=tuple(kind+str(d.mesh[layer][k]) for kind,layer in zip(kinds,('climate','rock','drainage')))
    assert set(tags)=={v for v in d.by_cell[k] if v.startswith(kinds)},(k,tags,d.by_cell[k])
    return tags


def bank_contacts(d,k,water):
    # The site clock is measured on the parent grid. A lake on an adjoining
    # parent does not warm this cell or supply meltwater to its snowpack.
    x,y=k%256*S,k//256*S
    lake=CLOCK.index('lake')
    contacts={}
    all_ticks=np.zeros(d.n*4,dtype=bool)
    for face,u,v in [('north',x,y),('south',x,y+S-1),('west',x,y),('east',x+S-1,y)]:
        a,b=across(u,v,face)
        h=a//S+256*(b//S)
        tick=(d.clock[:,lake,h//8]>>(h%8))&1
        if not tick.any():
            continue
        all_ticks|=tick.astype(bool)
        contacts[h]=tick.reshape(4,d.n).sum(1).tolist()
    assert water['allYearLand']
    assert all_ticks.reshape(4,d.n).sum(1).tolist()==water['measured']['bank']
    return contacts


def site(d,k):
    if k is None:
        return None
    tags=addresses(d,k)
    for name in tags:
        pair=d.records(name)
        assert all(pair[f]['profileId']==name and pair[f]['summary'] for f in ('pressure','rhythm'))
    climate,relief,basin=(d.by_profile[t] for t in tags)
    parent=d.parent(k,0,0,False)
    water=parent['water']
    source=water['measured']
    return dict(parent=k,owners=tags,adjacentLakeSteps=bank_contacts(d,k,water),terrain=only(parent['terrain'],'z uplift'),
        climate=only(climate,'climateExposurePressure coldPressure heatPressure temporalTrustworthiness '
                     'scarcityCadence shortageRecurrence foodStress ruptureFrequency'),
        relief=only(relief,'slopeBurden recoveryTempo reliefPersistence environmentalForgiveness'),
        basin=only(basin,'waterStress droughtPressure waterReliabilityInverse'),
        horizon=water['incomingRiseV'],season=only(parent['season'],'minK maxK warmSeconds'),
        water=only(source,'dry rain thaw snowEnd locallyBacked bank renewed paths newPaths dryGap localRun onsets'))


def edge(d,k,b):
    # Compare ordinary E/S neighbours only. Confirm a contact of exposed rock in the refined graph.
    x=k%256*S
    y=k//256*S
    for t in range(S):
        u=d.grid.token(x+(S-1 if b==k+1 else t),y+(t if b==k+1 else S-1))
        v=d.grid.token(x+(S if b==k+1 else t),y+(t if b==k+1 else S))
        if min(d.grid.decode(p)[-1] for p in (u,v))<=0:
            continue
        assert v in d.grid.faces(u)['east' if b==k+1 else 'south']
        return [u,v]
    return None


def local(d):
    src,h,loc,_=d.water
    a=src['data']
    dry={k for k,j in loc.items() if min(a['dry'][j])==d.n}
    by_address={k:addresses(d,k) for k in loc}
    rows=Counter()
    def condition(k):
        j=loc[k]
        shade=h['classified'][j] and h['rise'][j]>0
        low=min(r+t for r,t in zip(a['rain'][j],a['thaw'][j],strict=True))
        return shade,low
    for k in dry:
        _,land,_=by_address[k]
        shade,low=condition(k)
        rows[land,'classified']+=int(h['classified'][loc[k]])
        rows[land,'shelter']+=int(shade)
        rows[land,'wet']+=int(shade and low>0)
    for name,m in d.view['channels']['localWaterAccess']['values']:
        assert [rows[name,v] for v in ('classified','shelter','wet')]==[
            m['classifiedLandCells'],m['shelteredLandCells'],m['wateredLandCells']]
    pairs=[]
    for k in sorted(dry):
        for b in (k+1,k+256):
            if b not in dry or (b==k+1 and k%256==255) or by_address[b]!=by_address[k]:
                continue
            if not all(h['classified'][loc[t]] for t in (k,b)):
                continue
            if condition(k)[0]==condition(b)[0]:
                continue
            link=edge(d,k,b)
            if link:
                pairs.append((k,b,link))
    delta=lambda x:max(x)-min(x)
    matched=winner(pairs,lambda q:abs(h['rise'][loc[q[0]]]-h['rise'][loc[q[1]]]))
    mobile=winner([k for k in dry if delta(a['locallyBacked'][loc[k]])>0],
                  lambda k:delta(a['locallyBacked'][loc[k]]))
    shade=winner((k for k in dry if condition(k)[0] and condition(k)[1]>0),lambda k:condition(k)[1])
    named={}
    for key in ('climateExposurePressure','ruptureFrequency','scarcityCadence'):
        named[key]=winner(dry,lambda k:d.by_profile[by_address[k][0]][key])
    return dict(land=len(loc),openYear=len(dry),matchedOrdinaryEdges=len(pairs),matched=matched,
        changingQuarterCounts=sum(delta(a['locallyBacked'][loc[k]])>0 for k in dry),
        change=mobile,shelteredArrival=shade,landContrasts=named,
        sites={k:site(d,k) for k in sorted(set([mobile,shade,*named.values(),*(matched[:2] if matched else [])])-{None})})


def interval(row,n):
    result=np.zeros(n,dtype=bool)
    for i,(l,r) in enumerate(row['runs']):
        assert 0<=l<r<=n and (not i or l>row['runs'][i-1][1])
        result[l:r]=True
    assert row['duration']==result.sum() and row['count']==len(row['runs'])
    assert row['longest']==max((r-l for l,r in row['runs']),default=0)
    return result


def interval_controls():
    base=dict(duration=3,longest=2,count=2,runs=[[0,1],[2,4]])
    assert interval(base,4).tolist()==[True,False,True,True]
    bad=[dict(duration=2),dict(longest=1),dict(count=3),dict(runs=[[0,1],[1,3]]),
         dict(runs=[[0,2],[1,2]]),dict(runs=[[2,3],[0,2]]),dict(runs=[[0,1],[3,5]])]
    for edit in bad:
        try:
            interval({**base,**edit},4)
        except AssertionError:
            continue
        raise AssertionError('malformed interval accepted')
    return len(bad)


def first(mask):
    return int(mask.argmax()) if mask.any() else None


def routes(d):
    table={}
    for name,clock in d.view['channels']['laneWindows']['values']:
        scale=clock['year']
        direct,network,gale,usable,checked=[interval(v,scale) for v in
            (clock['direct'],clock['network'],clock['strong']['exposure'],clock['strong']['usable'],
             clock['envelope']['belowStrongInScope'])]
        assert not (direct&~network).any() and np.array_equal(direct&~gale,usable)
        assert not (checked&~usable).any()
        physical=d.records(name)['physical']
        assert physical['routeId']==name.split(':')[1]
        table[name]=dict(year=scale,direct=int(direct.sum()),network=int(network.sum()),
            alternateOnly=int((network&~direct).sum()),windDuringDirect=int((direct&gale).sum()),
            belowStrong=int(usable.sum()),verifiedEnvelope=int(checked.sum()),
            starts=clock['strong']['usable']['count'],longest=clock['strong']['usable']['longest'],
            exampleUnits=dict(alternate=first(network&~direct),wind=first(direct&gale),open=first(usable)),
            **only(d.by_profile[name],'travelExposure movementUncertaintyPressure navigationWindowReliability '
                   'blockedIntervalFrequency safeRouteIntervalStrength routeStructure'))
    ids={k:winner(table,lambda n:table[n][k]) for k in ('alternateOnly','windDuringDirect','travelExposure')}
    return dict(routes=len(table),withAlternate=sum(v['alternateOnly']>0 for v in table.values()),
        withOverlap=sum(v['windDuringDirect']>0 for v in table.values()),examples=ids,
        evidence={k:table[k] for k in sorted(set(ids.values())-{None})})


def evaluate(d):
    zones=dict(d.view['channels']['accessFragility']['values'])
    scope=[]
    for select in (min,max):
        if not zones:
            break
        name=select(sorted(zones),key=zones.get)
        owner=d.records(name)['physical']
        scope.append(dict(address=name,**only(owner,'isolation resupplyDifficulty regionalSegmentIds'),
                          **only(d.by_profile[name],'accessFragility peripheralExposure')))
    land=local(d)
    if land['matched']:
        u,v,line=land['matched']
        pair=[land['sites'][t] for t in (u,v)]
        assert all(pair[0][key]==pair[1][key] for key in ('owners','relief','climate','basin'))
        assert (pair[0]['horizon']>0)!=(pair[1]['horizon']>0)
        assert [d.grid.decode(q)[0] for q in line]==[u,v]
    return dict(seed=d.seed,pin=d.pin,ticksPerQuarter=d.n,local=land,navigation=routes(d),
                invalidIntervals=interval_controls(),isolation=scope)


if __name__=='__main__':
    args=argparse.ArgumentParser(description=__doc__)
    args.add_argument('out',type=Path)
    args.add_argument('--pin',required=True)
    opt=args.parse_args()
    print(json.dumps(evaluate(Detail(opt.out,opt.pin)),indent=1,allow_nan=False))
