"""Small fixed regressions. Independent of new generation and seed selection."""
import json
from pathlib import Path
import numpy as np
from scipy.sparse import csr_matrix
from sphere import Planet,arc,xyz
from strategy import coast,continents,N, SHAPE, LIMIT, evaluate, measure, paths, platforms
from region import refine


def baseline():
    archive = Path(__file__).resolve().parent.parent/'planetary/evidence/bindings'
    legs, bypasses, losses = [], [], []
    for seed in (2027808484,1168653571,1541067307,2027109451):
        row = json.loads((archive/f'{seed}-admission.json').read_bytes())
        assert row['seed']==seed
        old = row['transport']
        assert all(r['newKm']<=r['oldPathKm']+1e-8 for r in old['legs'])
        legs.append(len(old['legs']))
        bypasses.append(sum(r['addedEdges']>0 for r in old['legs']))
        for r in old['closures']:
            if not r['longerOrCut']:
                assert r['link'] and r['km']==r['blockedKm'] and seed==1168653571
                losses.append((r['id'],round(r['km'],2)))
    assert legs==[10,10,21,6] and sum(legs)==47
    assert bypasses==[1,6,6,0] and sum(bypasses)==13
    assert losses==[('island_passage_5644_4138',18707.07),('regional_passage_86383_86427',16213.97)]
    return dict(legs=legs,newAdjacency=bypasses,lost=losses)


def alternative():
    # The first graph has an equal alternative. Then lengthen, disconnect,
    # reopen. A route through any blocked vertex would fail reconstruction.
    g = csr_matrix([[0.,2,2,0],[2,0,0,2],[2,0,0,2],[0,2,2,0]])
    def run(*blocked):
        return paths(g,[(0,3)],blocked)[0,3]
    assert run()[0]==run(1)[0]==4
    g[0,2]=g[2,0]=4.
    before = run()
    assert run(1)==(6,[0,2,3]) and run(1,2)==(None,[]) and run()==before
    def score(distance):
        lane = dict(id='route',terminals=[1,3],km=2300)
        changes = [dict(id='route',km=distance)]
        closure = dict(id='passage',routeId='route',changes=changes,cell=0,widthKm=250,
                       km=2300,blockedKm=distance,type='island_chain_lock')
        return evaluate(dict(legs=[lane],closures=[closure]),0)
    detour, closed = score(2740), score(None)
    assert not detour['usefulness']['passes'] and closed['usefulness']['passes']
    assert closed['corridors'][0]['mandatoryCorridor']
    assert detour['corridors'][0]['alternativeRouteCount']==1
    assert detour==score(2740)
    return dict(detour=detour['usefulness']['score'],cut=closed['usefulness']['score'])


def surface(p):
    data = {k:np.zeros(SHAPE) for k in ('z','q','owners','bed','uplift')}
    z = data['z']
    z.fill(-.05)
    z[64,[255,0,3]] = .01
    data['bed'] = z.copy()
    data['uplift'][64,[255,0]] = .02
    data['bed'] -= data['uplift']
    r = refine(p,data)
    wet = (z<=0).astype(float)
    def run():
        return measure(p,z,data['q'],wet,r)[0]
    control = run()
    assert len(control['mountains'])==1 and len(control['regional']['islands'])==2
    assert control['regional']['landed']==2 and control['eligible'] is False
    assert not control['transport']['legs'] and not control['usefulness']['passes']
    wet[64,3] = .5
    changed = run()
    assert changed['regional']['landed']==1 and control['water']==changed['water']
    wet[64,3] = 0
    assert run()==control
    r['z'][0,0,0] = np.nan
    try:
        run()
    except ValueError as exc:
        assert 'regional support' in str(exc)
    else:
        raise AssertionError('damaged regional input accepted')
    # A common submarine saddle precedes the mainland. Simultaneous
    # attachment to mainland supplies no evidence of an independent group.
    land,area = np.arange(N),np.zeros(N)
    base = 64*256
    area[base] = LIMIT
    area[[base+2,base+4]] = 7
    z.fill(-1)
    z[64,[0,2,4]] = 1
    z[64,1:4:2] = [-.1,-.05]
    assert len(platforms(p,z.ravel(),land,area,[base+2,base+4]))==1
    z[64,3] = -.1
    assert not platforms(p,z.ravel(),land,area,[base+2,base+4])
    return dict(seamBodies=2,landings=[2,1,2],badRegion='rejected',equalSaddle='excluded')


def corner(p):
    z=np.full(SHAPE,-.05)
    z[0,2]=.02
    land=continents(z.ravel(),np.zeros(N),p.i,p.j)[1:]
    reg=refine(p,dict(z=z,bed=z,owners=z*0,uplift=z*0))
    # Top and left faces of subcell zero both meet coarse parent 255.
    assert 0 in reg['ids'] and 255 not in reg['ids']
    graph,parents,keys,*_=coast(p,z.ravel(),(z<=0).ravel(),reg,*land)
    u,v=[np.flatnonzero(keys==k).item() for k in (0,-256)]
    expected=arc(xyz(np.array([-3.5/8]),np.array([-3.5/8])),p.xyz[[255]])[0]/1000
    assert np.isclose(graph[u,v],expected) and graph[u,v]==graph[v,u]
    return dict(faces=2,moves=1,km=float(expected))


if __name__=='__main__':
    print(json.dumps(dict(corner=corner(Planet()),archive=baseline(),closure=alternative(),surface=surface(Planet())),indent=1))
