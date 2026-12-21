"""Measured paths first. The route owner sees no generated scores for missing pressure."""
import sys
import subprocess
import json
from itertools import combinations
from pathlib import Path
from collections import Counter
import numpy as np
from scipy.sparse.csgraph import dijkstra
from settings import HERE, ROOTS, HOLDOUT
from proof4 import read, Planet, load, fingerprint, unpack
from simulation import save,emit
from seeds import inputs
from pin import KM,digest
from tiles import surface, LIMIT, N, arc
from search4 import Navigator, check_length
from sills import terminals, STEP


def endpoints(t,spread,supp,expanded):
    # This is an assay of sampling sensitivity. Membership is not a game role.
    allowed={q for v in supp['linksToAncestry'] if v['supported'] for q in v['anchors']}
    body=t.area
    pools={}
    for i in spread:
        k=int(body[i])
        if t.oceanId[i]==t.ocean and t.sizes[k]>=7 and (expanded or k in allowed or t.sizes[k]>=LIMIT):
            pools.setdefault(k,[]).append(int(i))
    selected={}
    omissions=[]
    while pools and len(selected)<10:
        def score(k):
            # One major endpoint per physical body. Same principle as the Atlas-3
            # sensitivity run. Geographic diversity is measured by angular spread.
            return t.sizes[k]>=LIMIT,min((np.linalg.norm(t.xyz[t.bank[pools[k][0]]]-
                            t.xyz[t.bank[other[0]]]) for other in selected.values()),default=0),-k
        nextBody=max(pools,key=score)
        choices=pools.pop(nextBody)
        anchor=t.hinterland[choices[0]]
        selected[nextBody]=[k for k in choices if t.hinterland[k]==anchor]
        omissions.extend(k for k in choices if t.hinterland[k]!=anchor)
    return selected,dict(separateApproaches=omissions,unselected=sorted(pools))


def route(source):
    proc=subprocess.run(['node',HERE/'network.cjs'],input=json.dumps(source,allow_nan=False).encode(),
                        stdout=subprocess.PIPE,check=True)
    return json.loads(proc.stdout)


def trace(t,o,path,kind):
    parents=t.parent[path]
    lengths=arc(t.xyz[path[:-1]],t.xyz[path[1:]])/1000
    assert np.all(lengths>0) and len(lengths)
    def mean(k):
        q=o[k][8:,parents]
        return ((q[:,1:]+q[:,:-1])@lengths/(2*lengths.sum())).tolist()
    report=dict(count=len(path),trace=digest(t.tokens[path]),wind=mean('windSpeed'),
                rain=mean('rain'),temperature=mean('temperature'),rainHours=mean('rain_hours'),
                peak=mean('maxRate'),mechanicalStormScore=None)
    if kind=='sea':
        assert np.all(t.liquid[parents])
        report.update(open=(o['open'][8:,parents]>0).all(1).tolist(),
                      minDepthKm=float((-t.z[path]).min()*KM))
    elif kind=='land':
        assert np.all(t.clear[parents])
        report.update(dry=(o['lake'][8:,parents]==0).all(1).tolist(),
                      elevationGainKm=float(np.maximum(0,np.diff(t.z[path])).sum()*KM),
                      slope=float((np.abs(np.diff(t.z[path]))*KM/lengths).max()))
    return report


def graph(p,t,o,m,spread,inventory,expanded):
    selected,omitted=endpoints(t,spread,inventory,expanded)
    physical=[]
    paths={}
    rows=[]
    hubs=[]
    def add(a,b,kind,km,path):
        code=kind+'_'+a+'_'+b
        assert code not in paths and km>0
        paths[code]=path
        physical.append(dict(a=a,b=b,id=code,kind=kind,km=float(km)))
    # Primary dry cell maximizes measured distance from any landing on this
    # connected dry approach. Its physical location is not a historical centre.
    distances=dijkstra(t.landNet,indices=np.unique(t.bank),min_only=True)
    land=Navigator(t,t.landNet)
    water=Navigator(t,t.seaNet)
    for k,chosen in selected.items():
        access=t.hinterland[chosen[0]]
        inland=np.flatnonzero(t.access[t.parent]==access)
        assert np.isfinite(distances[inland]).all()
        deep=inland[np.argmax(distances[inland])]
        hub='access_'+str(int(access))
        hubs.append(hub)
        for i in chosen:
            site='berth_'+str(int(t.tokens[t.bank[i]]))+'_'+str(int(t.tokens[t.water[i]]))
            key='water_'+str(int(t.tokens[t.water[i]]))
            km,path=land.go(deep,t.bank[i],control=land.calls==0)
            assert km is not None
            add(hub,site,'land',km,path)
            add(site,key,'landing',t.coastDistance[i],np.array([t.bank[i],t.water[i]]))
            rows.append(dict(id=site,body=k,port=i,cell=t.portToken[i].tolist(),
                        hub=hub,core=int(t.tokens[deep]),water=key,slope=float(t.shoreSlope[i]),
                        open=t.operable[:,i].tolist()))
    nodes={r['water']:int(t.water[r['port']]) for r in rows}
    for (a,i),(b,j) in combinations(nodes.items(),2):
        km,path=water.go(i,j,control=water.calls==0)
        assert km is not None
        add(a,b,'sea',km,path)
    source=dict(physical=physical,ports=rows,endpoints=hubs,step=STEP,sea=t.ocean,
                macroSeed=inputs(m['seed'])['macroSeed'])
    ref=route(source)
    assert len(ref['candidateRoutes'])==len(hubs)*(len(hubs)-1)//2
    assert all(r['land']>=2 and r['changes']>=2 for r in ref['candidateRoutes'])
    return source,paths,omitted,ref,water


def scope(t,source,paths,selected,records):
    nodes=np.array([t.water[r['port']] for r in source['ports']],int)
    sea=[e for e in source['physical'] if e['kind']=='sea']
    tracks={e['id']:set(map(int,t.parent[paths[e['id']]])) for e in sea}
    lookup={r['water']:r['body'] for r in source['ports']}
    summary=Counter()
    for cut in records:
        if cut['sea']!=t.ocean:
            continue
        cells=set(cut['block'])
        affected=[e for e in sea if tracks[e['id']]&cells]
        if not any(e['id'] in selected for e in affected):
            summary['inactive']+=1
            continue
        if cells.intersection(map(int,t.parent[nodes])):
            summary['accessLost']+=1
            continue
        # The naval endpoints must have a way out after closure.
        if any(set(map(int,t.parent[t.seaNet.indices[t.seaNet.indptr[k]:t.seaNet.indptr[k+1]]]))<=cells
               for k in nodes):
            summary['isolatedTerminal']+=1
            continue
        summary['surveyed']+=1
        yield cut,affected,lookup
    yield None,summary,None


def survey(p,t,source,paths,ref,nav,records,o):
    selected={e for row in ref['candidateRoutes'] for e in row['edgePathIds']}
    changes=[]
    study=[]
    detours={}
    events={}
    seen=set()
    counts=Counter()
    checked=False
    for cut,affected,lookup in scope(t,source,paths,selected,records):
        if cut is None:
            counts.update(affected)
            break
        cells=cut['block']
        remap={}
        code='pass_'+str(cut['banks'][0])+'_'+str(cut['banks'][1])+'_'+str(cells[0])
        assert code not in seen
        seen.add(code)
        for e in affected:
            key=e['id']
            old=paths[key]
            km,line=nav.go(old[0],old[-1],cells,control=not checked)
            checked=True
            assert km is None or km>=e['km']-1e-8
            if km is None:
                assert cut['cut']
            else:
                ident=code+'__'+key
                detours[ident]=line
                events[ident]=trace(t,o,line,'sea')
            remap[key]=km
        def impact(e):
            km=remap[e['id']]
            return float('inf') if km is None else km/e['km']
        linked=[e for e in affected if e['id'] in selected]
        significant=[e for e in linked if remap[e['id']] is None or remap[e['id']]-e['km']>cut['span']]
        # Preserve the physical disconnection predicate of surveyCoastalInlets.
        # A detached same-bank inlet cannot be inferred merely from a detour.
        typ=cut['type']
        if typ=='coastal_inlet':
            legal=[e for e in linked if remap[e['id']] is None and
                   cut['bodies'][0] in (lookup[e['a']],lookup[e['b']])]
        elif typ=='island_chain_lock':
            legal=significant if cut['family'] else []
        elif typ=='narrow_strait':
            # The legacy strait family requires independently witnessed basin
            # identity. A line between continents alone does not provide it.
            legal=[]
        else:
            legal=[]
        target=max(legal or significant or linked,key=impact)
        visits=t.parent[paths[target['id']]]
        cell=next(int(i) for i in visits if i in cells)
        counts['disconnections' if remap[target['id']] is None else 'detours']+=1
        counts['significant']+=int(bool(significant))
        counts['permitted']+=int(bool(legal))
        changes.append(dict(id=code,edge=target['id'],edges=remap,cell=cell,
                            type=typ,family=cut['family'],width=cut['km'],permitted=bool(legal)))
        study.append(dict(id=code,block=cells,banks=cut['banks'],type=typ,
                    lane=target['id'],before=target['km'],after=remap[target['id']],
                    span=cut['span'],changed=len(remap),significant=bool(significant)))
    return changes,study,detours,events,dict(counts)


def solve(p,t,o,m,inventory,records,spread,expanded,base):
    src,paths,missing,ref,nav=graph(p,t,o,m,spread,inventory,expanded)
    changes,report,detours,weather,counts=survey(p,t,src,paths,ref,nav,records,o)
    cost=route(dict(src,closures=changes))
    assert ref['candidateRoutes']==cost['candidateRoutes']
    assert cost['usefulness']['minimum']==.30 and cost['operationalCost'] is None
    assert all(len(set(link))==2 for link in cost['links'])
    # Restore a baseline after closure and independently disallow duplicate dependency evidence.
    assert ref==route(src)
    if changes:
        again=route(dict(src,closures=changes+changes))
        assert again['links']==cost['links'] and again['chokepoints']==cost['chokepoints']
    for edge in src['physical']:
        key=edge['id']
        weather[key]=trace(t,o,paths[key],edge['kind'])
    used={k for r in cost['candidateRoutes'] for k in r['edgePathIds']}
    sampled=[e['id'] for e in src['physical'] if e['kind']=='sea' and e['id'] in used]
    severe=[]
    for entry in cost['diagnostics']:
        for row in entry['rows']:
            if row['otherPath'] or row['after'] is None or row['after']>row['before']:
                severe.append(dict(id=entry['id'],**row))
    support=[dict(id=e,km=next(v['km'] for v in src['physical'] if v['id']==e),
                  seasons=sum(weather[e]['open']),meanWind=float(np.mean(weather[e]['wind'])),
                  meanRain=float(np.mean(weather[e]['rain']))) for e in sampled]
    summary=dict(physical=len(paths),lanes=sum(e['kind']=='sea' for e in src['physical']),
             ports=len(src['ports']),endpoints=len(src['endpoints']),used=len(sampled),
             measures=counts,priceEffects=len(severe),example=severe[:3],
             alternativePort=sum(r['otherPath'] is True for r in severe),
             lost=sum(r['after'] is None for r in severe),seasonAccess=dict(Counter(str(row['seasons']) for row in support)),
             routes=len(cost['candidateRoutes']),support=support,records=cost['links'],score=cost['usefulness'],
             missing=missing,missingStormRemainsNull=True,restored=True,
             doublingBlocked=any(c['independent'] for c in cost['diagnostics']),
             astar=nav.calls,settled=nav.visited)
    full=dict(input=src,closures=changes,report=report,owner=cost,weather=weather)
    summary.update(evidence=fingerprint(full))
    suffix='expanded' if expanded else 'linked'
    seed=m['seed']
    emit(base/f'{seed}-{suffix}.json',full)
    save(base/f'{seed}-{suffix}.npz',**{k:t.tokens[v] for k,v in {**paths,**detours}.items()})
    return summary


def run(p,y,seed,folder='joint'):
    base=y/folder
    inventory=read(base/f'{seed}-cuts.json')
    m,x,o=load(p,y,seed,folder,pinned=inventory['identity'])
    records=read(base/f'{seed}-sections.json')
    v=unpack(base/f'{seed}-ports.npz')
    t=surface(p,x,o)
    assert t.coverage(p,o)==inventory['coverage']
    assert fingerprint(records)==inventory['sections']
    assert np.array_equal(v['pairs'],t.portToken) and np.array_equal(v['wet'],t.operable)
    one,spread=terminals(p,t)
    assert np.array_equal(one,v['single']) and np.array_equal(spread,v['distributed'])
    report=dict(seed=seed,identity=inventory['identity'],cuts=fingerprint(inventory))
    for group in ('linked','expanded'):
        result=solve(p,t,o,m,inventory,records,spread,group=='expanded',base)
        report[group]=result
        print(seed,group,{k:result[k] for k in ('ports','used','measures','routes','priceEffects')},
              result['score']['score'],flush=True)
    emit(base/f'{seed}-route-proof.json',report)


if __name__=='__main__':
    y=Path(sys.argv[1])
    p=Planet()
    for key in sys.argv[2:]:
        run(p,y,int(key))
