"""Independent vertex cuts and stability of inferred maritime dependencies."""
import json,sys
from itertools import combinations
from pathlib import Path
import numpy as np
from pin import digest,SHAPE
from sphere import Planet,N
from region import refine
from strategy import coast,continents,labels,measure,paths,geometry,transport,evaluate,LIMIT
from identity import evidence,controls
from heritage import build,LAB


def cuts(neighbors,wet):
    # Iterative undirected low-link algorithm. Parallel faces between
    # two centres represent the same connection in a vertex removal.
    ids=np.flatnonzero(wet)
    root=int(ids[0])
    first={root:0}
    low={root:0}
    up={root:None}
    todo=[(root,iter(neighbors[root]))]
    answer=set()
    children=0
    while todo:
        a,edges=todo[-1]
        b=next(edges,None)
        if b is None:
            todo.pop()
            v=up[a]
            if v is not None:
                low[v]=min(low[v],low[a])
                if v!=root and low[a]>=first[v]:
                    answer.add(v)
        elif wet[b] and b!=up[a]:
            if b in first:
                low[a]=min(low[a],first[b])
            else:
                children+=int(a==root)
                up[b]=a
                first[b]=low[b]=len(first)
                todo.append((int(b),iter(neighbors[b])))
    assert len(first)==len(ids)
    if children>1:
        answer.add(root)
    return sorted(map(int,answer))


def survey(p,marine,graph,parent,ports,primary):
    allcuts=cuts(p.neighbors,marine)
    results=[]
    for cell in allcuts:
        wet=marine.copy()
        wet[cell]=False
        groups=labels(wet,p.i,p.j)
        def partitions(selected):
            bins={}
            for t,v in selected.items():
                if parent[v]!=cell:
                    bins.setdefault(groups[parent[v]],[]).append(v)
            return list(bins.values())
        bins=partitions(ports)
        if len(bins)<2:
            continue
        def count(pool):
            return sum(len(a)*len(b) for a,b in combinations(pool,2))
        a,b=bins[0][0],bins[1][0]
        block=np.flatnonzero(parent==cell)
        before,line=paths(graph,[(a,b)])[a,b]
        after,_=paths(graph,[(a,b)],block)[a,b]
        assert before>0 and after is None and cell in parent[line]
        results.append(dict(cell=cell,blocked=len(block),allPairs=count(bins),
            selectedPairs=count(partitions(primary)),vertices=[a,b],lengthKm=before,afterKm=after))
    return dict(cuts=len(allcuts),cutHash=digest(np.array(allcuts)),portCuts=results,
        allPorts=len(ports),selected=len(primary),selectedCuts=sum(t['selectedPairs']>0 for t in results))


def run(p,d,folder,i,prior=False):
    from pin import PAIRS
    seed=PAIRS[i]['integrated']['seed']
    x=dict(np.load(folder/f'{seed}.npz'))
    log=json.loads((folder/f'{seed}.json').read_bytes())
    assert json.loads(str(x['identity']))==log['identity']
    z=x['z']
    geo={k:x[k].reshape(SHAPE) for k in ('z','q','bed','uplift','owners')}
    if not prior:
        truth=build(p,d,i)
        assert truth['report']==log['geology'] and log['identity']['version']==LAB
        for key in truth.keys()-{'report'}:
            assert np.array_equal(truth[key].ravel(),x[key].ravel())
    wet=x['wetFraction'][-1]
    assert np.array_equal(wet,(z<=0)|(x['lake'][-1]>0))
    reg=refine(p,geo)
    assert np.array_equal(reg['z'],x['fineZ'])
    if not prior:
        # Legacy uplift test expects every non-compressive term in its datum.
        reg['bed']=geo['bed']+x['igneous']+x['abrasion']
    ref,mask=measure(p,geo['z'],geo['q'],wet.reshape(SHAPE),reg)
    if prior:
        archive=json.loads((folder/f'{seed}-strategy.json').read_bytes())
        assert all(archive[k]==v for k,v in ref.items())
    _,land,area=continents(z,geo['q'].ravel(),p.i,p.j)
    graph,parent,tokens,start,ports,islands,water,marine=coast(p,z,wet,reg,land,area)
    nodes={r['port']['water']:int(start[r['port']['water']//64]+r['port']['water']%64) for r in ports}
    ts={v for leg in ref['transport']['legs'] for v in leg['terminals']}
    main={v:nodes[v] for v in ts}
    independent=survey(p,marine,graph,parent,nodes,main)
    result=dict(seed=seed,identity=log['identity'],independent=independent,
        legacyMeasure=dict(legs=len(ref['transport']['legs']),links=len(ref['links']),
            score=ref['usefulness']['rawScore'],closures=ref['transport']['closures']))
    if prior:
        return result
    support,mountains=evidence(p,x)
    # Reserve existing landfall and size predicates. An independent platform
    # by itself is insufficient in the ancestry-qualified survey.
    allowed={r['anchor'] for r in ports if 7<=r['cells']<LIMIT}
    families=[]
    for row in support['families']:
        known=sorted(allowed.intersection(row['anchors']))
        if len(known)>1:
            families.append(dict(parentAnchors=known))
    lanes,roads,throats=transport(p,graph,parent,tokens,start,ports,marine,wet,land,area,families)
    active=evaluate(lanes,next(r['anchor'] for r in water if r['open']))
    assert active['usefulness']['minimum']==.30
    # Physical path diagnostics. Retain the old geometric score alongside
    # the new survey, do not impute weather pressure from rainfall.
    dry=(z>0)&(wet==0)
    access=labels(dry,p.i,p.j)
    size=np.bincount(access[dry],minlength=N)
    def exposure(legs):
        pairs=[tuple(nodes[t] for t in v['terminals']) for v in legs]
        trace=paths(graph,pairs)
        records=[]
        for row,pair in zip(legs,pairs):
            length,line=trace[pair]
            assert geometry(tokens,line)['digest']==row['digest'] and length==row['km']
            ids=parent[line]
            km=np.asarray(graph[line[:-1],line[1:]]).ravel()
            def average(key):
                a=x[key][:,ids]
                return ((a[:,1:]+a[:,:-1])@km/(2*length)).tolist()
            records.append(dict(lane=row['id'],rainKgM2=average('rain'),activeSeconds=average('activeSeconds'),
                                correctedCost=None))
        return records
    for port in ports:
        cell=port['port']['land']//64
        assert dry[cell]
        port['dryAccessCells']=int(size[access[cell]])
    result.update(support=support,oldProtocolExposure=exposure(ref['transport']['legs']),
        terminals=ports,water=water,regional=ref['regional'],continents=ref['continents'],
        unknown=ref['unknown'],reasons=ref['reasons'],eligible=ref['eligible'],
        linkedFamilies=families,transport=lanes,exposure=exposure(lanes['legs']),**active)
    masks=dict(mountains=mountains,routeSurvey=mask['routes'],qualified=roads,throats=throats,
               independent=np.isin(np.arange(N),[k['cell'] for k in independent['portCuts']]))
    np.savez_compressed(folder/f'{seed}-links.npz',**masks)
    result['masks']=digest(*masks.values())
    return result


if __name__=='__main__':
    d,u,t=map(Path,sys.argv[1:4])
    p=Planet()
    assert cuts([[1],[0,2],[1,3],[2]],np.ones(4,bool))==[1,2]
    assert not cuts([[1,2],[0,2],[0,1]],np.ones(3,bool))
    for k in sys.argv[4:]:
        i=int(k)
        old=run(p,d,u/'joint',i,True)
        for mode in ('joint','repeat'):
            data=run(p,d,t/mode,i)
            data.update(atlas2=old,tests=controls(p))
            print(mode,data['seed'],[(r['independent']['cuts'],len(r['independent']['portCuts'])) for r in (old,data)],flush=True)
            (t/mode/f"{data['seed']}-links.json").write_text(json.dumps(data,allow_nan=False,indent=1)+'\n')
