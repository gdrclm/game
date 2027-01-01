"""Check actual shortest same-port walks against the time-dependent component witness."""
from pathlib import Path
from hashlib import sha256
import sys
import json
import numpy as np
from scipy.sparse.csgraph import dijkstra
from local_water import require,read,digest,content,fingerprint,unpack,row,windows,Planet
from roots import CONFIRMED
from shore_source import measured
from shore_join import verify


def mask(item,n):
    r=np.zeros(n,bool)
    for begin,end in item['intervals']:
        r[begin:end]=True
    require(item==windows(r),'intervals')
    return r


def route(t,a,b,wet):
    # t.graph has the actual central angles including coarse/fine connectors and polar edges.
    src,dst=t.water[[a,b]]
    require(wet.shape==t.liquid.shape and not (wet&~t.liquid).any(),'land in route')
    if not wet[t.parent[[src,dst]]].all():
        return None
    d,previous=dijkstra(t.graph(wet),indices=src,return_predecessors=True)
    if not np.isfinite(d[dst]):
        return None
    reverse=[dst]
    while reverse[-1]!=src:
        here=previous[reverse[-1]]
        require(here>=0 and len(reverse)<len(t.tokens),'trace')
        reverse.append(here)
    index=[t.bank[a],*reverse[::-1],t.bank[b]]
    km=d[dst]+.5*(t.coastDistance[a]+t.coastDistance[b])
    return dict(a=int(t.area[a]),b=int(t.area[b]),sea=int(t.oceanId[a]),km=float(km),path=t.tokens[index].tolist())


def prove(t,main,ports,path,wet,air):
    verify(t,[path],main)
    a,b=ports
    ids=t.address(path['path'])
    require(np.array_equal(ids[[0,1,-1,-2]],[t.bank[a],t.water[a],t.bank[b],t.water[b]]),'changed contact')
    require(np.all(wet[t.parent[ids[1:-1]]]) and air[a] and air[b],'closed support')
    return np.unique(t.parent[ids[1:-1]])


def explain(t,main,path,raw,clock,book):
    ports=path['ports']
    a,b=ports
    dur=len(clock)
    direct=mask(path['line'],dur)
    same=mask(path['samePort'],dur)
    ends=mask(path['ends'],dur)
    require(not (direct&~same|same&~ends).any(),'overlap')
    require(path['trace']==digest(np.array(raw['path'])) and path['km']==raw['km'],'wrong initial trace')
    support=(book['signals']&1)!=0
    reach=support[book['link'][ports]].all(0)
    require(np.array_equal(ends,reach),'separate contact windows')
    def edge(step):
        return support[:,step][book['link']]
    cells=t.parent[t.address(raw['path'][1:-1])]
    require(np.array_equal(direct,reach&clock[:,cells].all(1)),'direct window')
    greedy=same&~direct
    pending=greedy.copy()
    # Restrict to increasingly open masks only as an ordering heuristic. No threshold or discard.
    order=np.argsort(clock.sum(1),kind='stable')
    anchors=[]
    steps=np.flatnonzero(direct)
    for step in (steps[[0,-1]].tolist() if len(steps) else []):
        ref=route(t,a,b,clock[step])
        prove(t,main,ports,ref,clock[step],edge(step))
        require(np.isclose(ref['km'],raw['km'],rtol=2e-12),'shorter route at fixed landings')
        anchors.append(dict(step=step,km=ref['km']))
    challenge=0
    alternatives=[]
    for step in order:
        if not pending[step]:
            continue
        wet=clock[step]
        alternate=route(t,a,b,wet)
        require(alternate is not None,'false link')
        ids=prove(t,main,ports,alternate,wet,edge(step))
        # On the open grid no route can be shorter than the true static minimum.
        require(alternate['km']>=raw['km']-1e-8,'shorter wet alternative')
        possible=reach&clock[:,ids].all(1)
        require(not (possible&~same).any(),'unobserved alternative')
        coverage=possible&pending
        require(coverage[step],'wrong date')
        pending&=~coverage
        record=dict(step=int(step),closedParents=np.unique(cells[~wet[cells]]).tolist(),
                    active=windows(possible),new=windows(coverage),shortestAtStep=alternate)
        alternatives.append(record)
        if challenge==0:
            closed=wet.copy()
            closed[t.parent[t.water[a]]]=False
            assert route(t,a,b,closed) is None
            broken=alternate['path'].copy()
            del broken[2]
            for bad,water in [(raw,wet),(alternate,closed),({**alternate,'path':broken},wet),
                              ({**alternate,'km':alternate['km']+1},wet),
                              ({**alternate,'path':alternate['path'][:-2]+[raw['path'][1],raw['path'][-1]]},wet)]:
                try:
                    prove(t,main,ports,bad,water,edge(step))
                except ValueError:
                    challenge+=1
                else:
                    raise AssertionError('unsupported bypass accepted')
    assert not pending.any() and sum(r['new']['count'] for r in alternatives)==greedy.sum()
    return dict(ports=ports,initial=raw,direct=path['line'],same=path['samePort'],proof=alternatives,
                control=anchors,missed=int(greedy.sum()),negative=challenge+1)


def inspect(q,out):
    cohort=[]
    p=Planet()
    for s,src in CONFIRMED.items():
        dest=out/f'{s}-marine-pairs.json'
        cert=row('marine-pairs',s)
        require(sha256(dest.read_bytes()).hexdigest()==cert['sha'],'input')
        data=read(dest)
        require(data['physical']==src['origin'] and data['clock']==src['ledger'],'dated input')
        paths=[(g['archipelagoId'],p) for g in data['groups'] for e in g['pairs'] for p in e['paths']
               if p['line']!=p['samePort']]
        require(sum(p['samePort']['count']-p['line']['count'] for _,p in paths)==cert['bypass'],'coverage')
        if not paths:
            continue
        t,bank,bodies,origin,m=measured(p,q,s)
        main={v['anchorCell'] for v in bodies['continents']}
        raw=read(out/f'{s}-shore.json')
        book=unpack(out/f'{s}-access.npz')
        receipt=read(out/f'{s}-access.json')
        motion=unpack(out/f'{s}-motion.npz')
        proof=read(out/f'{s}-motion.json')
        require(fingerprint(proof)==row('motion',s)['receipt'] and content(motion)==proof['fields'],'physical')
        require(fingerprint(receipt)==row('approach',s)['record'] and receipt['trace']==content(book),'approach')
        require(fingerprint(raw)==row('shore',s)['shore'] and origin==data['physical'],'line')
        ranks={(v['a'],v['b']):v for v in raw['rows']}
        clock=np.unpackbits(motion['window'],axis=1,bitorder='little').astype(bool)
        for group,path in paths:
            proof=explain(t,main,path,ranks[path['a'],path['b']],clock,book)
            cohort.append(dict(seed=s,origin=origin,sha=cert['sha'],group=group,dt=data['dt'],**proof))
    return cohort


if __name__=='__main__':
    print(json.dumps(inspect(*map(Path,sys.argv[1:])),indent=1,allow_nan=False))
