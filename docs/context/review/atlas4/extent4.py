"""Measure V2 physical predicates without issuing an approved admission decision."""
import sys
import json
from pathlib import Path
import numpy as np
from settings import HERE
from proof4 import read,Planet,load,fingerprint
from tiles import surface,LIMIT,N,digest
from sampling4 import Sampling,adjacent
from sills import memberships


def shape(parentCells,mask):
    if mask.shape!=(len(parentCells),8,8) or mask.dtype!=bool:
        raise ValueError('invalid footprint')
    # Within-parent witnesses suffice for a positive. False requires a search
    # across edges in general. Here every eligible parent has preserved sign.
    cells=int(mask.sum())
    block=mask[:,:-1,:-1]&mask[:,1:,:-1]&mask[:,:-1,1:]&mask[:,1:,1:]
    inside=mask[:,1:-1,1:-1]&mask[:,:-2,1:-1]&mask[:,2:,1:-1]&mask[:,1:-1,:-2]&mask[:,1:-1,2:]
    if len(parentCells)>1 and not (block.any() and inside.any()):
        raise ValueError('need cross-parent witness')
    return dict(cells=cells,square=bool(block.any()),interior=bool(inside.any()),
                shaped=bool(cells>=16 and block.any() and inside.any()))


def controls():
    q=np.zeros((1,8,8),bool)
    q[0,2:6,2:6]=True
    assert shape([0],q)['shaped']
    q[0,2,2]=False
    assert not shape([0],q)['shaped']
    q[:]=False
    q[0,:2]=True
    assert shape([0],q)['cells']==16 and not shape([0],q)['interior'] and not shape([0],q)['shaped']
    return ['16','15','line']


def inspect(p,y,seed):
    base=y/'joint'
    cuts=read(base/f'{seed}-cuts.json')
    report=read(base/f'{seed}-route-proof.json')
    kin=read(base/f'{seed}-identity.json')
    m,x,o=load(p,y,seed,pinned=cuts['identity'])
    t=surface(p,x,o)
    cover=t.coverage(p,o)
    assert cover==cuts['coverage']
    assert cuts['certificate']==fingerprint(kin) and report['cuts']==fingerprint(cuts)
    assert len(kin['continents'])==int((t.sizes>=LIMIT).sum())
    local=Sampling(p,x,t)
    bodies={}
    for i in kin['islands']:
        k=i['anchor']
        parents=np.flatnonzero(t.body==k)
        assert len(parents)==i['cells']<LIMIT
        group=64*parents[:,None]+np.arange(64)
        check=shape(parents,local.get(group).reshape(-1,8,8)>0)
        edges=np.flatnonzero(t.area==k)
        bank=t.tokens[t.bank[edges]]
        water=t.tokens[t.water[edges]]
        assert np.all((adjacent(p,bank)==water[:,None]).any(1))
        assert np.all(local.get(bank)>0) and np.all(local.get(water)<=0)
        wet=t.oceanId[edges]
        openSite=wet==t.ocean
        year=t.operable[:,edges].all(0)
        assert check['cells']==64*len(parents)
        bodies[k]=dict(anchor=k,**check,areas=len(parents),sites=len(bank),open=int(openSite.sum()),
              closed=int((~openSite).sum()),anyTime=bool(t.operable[:,edges[openSite]].any()),
              perennial=int(np.sum(year&openSite)),crossing=bool((wet!=t.ocean).any() and openSite.any()),
              seas=sorted(set(map(int,wet))),edges=digest(bank,water))
    assert set(bodies)==set(np.flatnonzero((t.sizes>0)&(t.sizes<LIMIT)))
    # Reachability of all port pairs was checked by mixed-graph connected components and the
    # corresponding shortest-path forests. A hypothetical inland link never joins two seas.
    values=list(bodies.values())
    links=memberships(kin)
    supported=[]
    for row in links:
        if not row['supported']:
            continue
        members=[bodies[k] for k in row['anchors']]
        supported.append(dict(id=row['id'],anchors=row['anchors'],
            cells=[q['areas'] for q in members],bothOpen=all(q['open']>0 for q in members),
            bothShaped=all(q['shaped'] for q in members),
            passSizeTest=all(q['areas']>=7 for q in members)))
    witness=lambda pred:sum(bool(pred(a)) for a in values)
    available=witness(lambda a:a['open'] and a['shaped'])
    tally=dict(total=len(values),areaMacro=sum(a['areas'] for a in values),shaped=witness(lambda a:a['shaped']),
        squares=witness(lambda a:a['square']),interior=witness(lambda a:a['interior']),
        withAnyLandfall=witness(lambda a:a['sites']),openAccess=available,
        secondaryOnly=witness(lambda a:a['closed'] and not a['open']),straddles=witness(lambda a:a['crossing']),
        openWarmAtLeastOnce=witness(lambda a:a['anyTime']),openAllSeasons=witness(lambda a:a['perennial']),
        sevenWithOpenContact=witness(lambda a:a['areas']>=7 and a['open']),
        connectedInPrincipalSea=available if cover['water']['servedComponents']>=1 else 0,
        physicalRecordDigest=fingerprint(values),waterForest=cover['water']['forest'])
    bodyCount=len(kin['continents'])
    supportedCount=sum(a['supported'] for a in kin['continents'])
    blockers=[]
    if bodyCount<2:
        blockers.append('continent_count')
    elif supportedCount<2:
        blockers.append('connected_continental_support')
    if not kin['mountains']:
        blockers.append('mountain_system')
    # Only the physical predicates above are established. True strategic roles and
    # historical hotspot-derived archipelago inputs require different measurements.
    return dict(seed=seed,identity=cuts['identity'],minimumAreaMacro=.25,minimumLand=LIMIT,subdivision=8,
        continents=bodyCount,supported=supportedCount,ranges=len(kin['mountains']),islands=tally,
        localized=supported,chokesInLengthAssay=len(report['linked']['records']),
        provisionalScore=report['linked']['score']['rawScore'],geographicFailures=blockers,
        v2Admission=None,unknown=['archipelago','measured_maritime_chokepoint'])


if __name__=='__main__':
    p=Planet()
    print(json.dumps(dict(controls=controls(),worlds=[inspect(p,Path(sys.argv[1]),int(s))
                    for s in sys.argv[2:]]),indent=1,allow_nan=False))
