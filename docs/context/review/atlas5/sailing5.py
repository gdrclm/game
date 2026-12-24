"""Measured paths, time-coincident route alternatives and unrestricted reachability."""
import json
from pathlib import Path
import sys
import numpy as np
from lab5 import VERSION
from certified5 import frozen
from replay5 import receipt
from simulation import save,emit,Planet,N
from proof4 import fingerprint,read,unpack
from tiles import surface
from ledger5 import content
from network5 import endpoint_coverage
from links5 import physical,reference,windows
from exposure5 import TimeSupport,unroll,pack,prescribed_wind,directional,movement


def node_tokens(t,src):
    lookup={}
    def assign(name,value):
        if lookup.setdefault(name,int(value))!=value:
            raise ValueError('incompatible physical anchor')
    for row in src['ports']:
        k=row['port']
        if (row['cell']!=t.portToken[k].tolist() or row['open']!=t.operable[:,k].tolist() or
                t.hinterland[k]!=int(row['hub'].split('_')[1]) or t.area[k]!=row['body'] or
                t.oceanId[k]!=src['sea']):
            raise ValueError('wrong active landing')
        assign(row['water'],row['cell'][1])
        assign(row['id'],row['cell'][0])
        assign(row['hub'],row['core'])
    return lookup


def candidate_path(nodes,by_id,paths,route):
    walk=route['nodePathIds']
    segments=route['edgePathIds']
    if (len(walk)!=len(segments)+1 or walk[0]!=route['fromEndpointId'] or walk[-1]!=route['toEndpointId']
            or len(set(walk))!=len(walk)):
        raise ValueError('route endpoints')
    actual=[]
    for a,b,key in zip(walk[:-1],walk[1:],segments,strict=True):
        edge=by_id[key]
        step=paths[key]
        if (edge['a'],edge['b'])==(b,a):
            step=step[::-1]
        elif (edge['a'],edge['b'])!=(a,b):
            raise ValueError('disconnected edge')
        if step[0]!=nodes[a] or step[-1]!=nodes[b]:
            raise ValueError('anchor substitution')
        actual.append(step if not actual else step[1:])
    if not np.isclose(sum(by_id[x]['km'] for x in segments),route['km'],rtol=1.e-12,atol=1.e-9):
        raise ValueError('route length')
    return np.concatenate(actual)


def sampled(src,openings):
    """Transitive closure of all measured primary edges at each instant."""
    graph={name:i for i,name in enumerate(sorted(set(node for edge in src['physical']
                                             for node in (edge['a'],edge['b']))))}
    shape=next(iter(openings.values())).shape
    if len(shape)!=1:
        raise ValueError('availability series')
    n=len(graph)
    packed=np.zeros((n,n,*shape),np.uint8)
    for edge in src['physical']:
        i,j=graph[edge['a']],graph[edge['b']]
        packed[i,j]|=openings[edge['id']]
        packed[j,i]|=openings[edge['id']]
    # Reachability, no assumption of uniform operating cost.
    for k in range(n):
        packed|=packed[:,k:k+1]&packed[k:k+1]
    idx=np.array([graph[node] for node in src['endpoints']],int)
    return packed[idx[:,None],idx[None,:]]


def full_graph(p,t,support,nodes,ends):
    chosen=np.array([nodes[name] for name in ends],np.int32)
    macro=t.parent[chosen]
    land=~t.liquid
    if np.any(~land[macro]) or len(set(macro.tolist()))!=len(ends):
        raise ValueError('non-distinct or submerged endpoints')
    matrix=physical(p.i,p.j,land,macro,support.active)
    samples=sorted(set([0,support.n-1,support.n,2*support.n-1,2*support.n,
                    3*support.n-1,3*support.n,len(matrix)-1,int(np.argmin(support.active.sum(1)))]))
    for k in samples:
        state=support.active[k]
        ref=reference(p.i,p.j,land,macro,state)
        if not np.array_equal(matrix[k],ref):
            raise ValueError('macro component mismatch')
    for k in sorted(set([0,samples[-1],int(np.argmin(support.active.sum(1)))])):
        fine=reference(t.i,t.j,t.z>0,chosen,support.active[k,t.parent])
        if not np.array_equal(matrix[k],fine):
            raise ValueError('stitched component mismatch')
    return matrix,len(samples)


def attest(p,support,wind,o,data,paths):
    t=support.t
    src=data['input']
    owners=data['owner']
    by_id={r['id']:r for r in src['physical']}
    nodes={key:int(t.address([token])[0]) for key,token in node_tokens(t,src).items()}
    assert len(by_id)==len(src['physical'])
    if set(paths)!=set(data['weather']):
        raise ValueError('unbound path')
    clocks={}
    decoded={}
    records={}
    verified=0
    def one(name,edge,closure=None):
        nonlocal verified
        path=movement(t,o,edge,paths[name],data['weather'][name],closure)
        if path[0]!=nodes[edge['a']] or path[-1]!=nodes[edge['b']]:
            raise ValueError('movement endpoints')
        row=support.path(path)
        v=support.observe(row)
        kind=edge['kind']
        old=data['weather'][name]
        if kind!='landing' and old['open' if kind=='sea' else 'dry']!=v['endpoints']:
            raise ValueError('incorrect time intersection')
        measured=directional(p,t,path,wind)
        if verified<16 or closure is None:
            reverse=directional(p,t,path[::-1],wind)
            for a,b in [('forward','opposing'),('opposing','forward'),('peak','peak'),('lateral','lateral')]:
                assert abs(measured[a]-reverse[b])<1.e-10
            assert np.array_equal(row,support.path(path[::-1]))
            verified+=1
        records[name]=dict(type=kind,dates=v,direction=measured,source=old['trace'],
                           lengthKm=edge['km'],peakRainAlongRoute=max(old['peak']))
        clocks[name]=row
        return path
    for name,e in by_id.items():
        decoded[name]=one(name,e)
    changes=[]
    for closure,section in zip(data['closures'],data['report'],strict=True):
        assert closure['id']==section['id']
        for key,distance in closure['edges'].items():
            name=closure['id']+'__'+key
            before=unroll(clocks[key][0],support.count)
            assert np.isin(t.parent[decoded[key]],section['block']).any()
            if distance is None:
                assert name not in paths
                after=np.zeros_like(before)
            else:
                one(name,dict(by_id[key],km=distance),section['block'])
                after=unroll(clocks[name][0],support.count)
            changes.append(dict(id=closure['id'],edge=key,noPhysicalBypass=distance is None,
                     additionalClosedSteps=int(np.sum(before&~after)),bypassOnlySteps=int(np.sum(~before&after))))
    if set(clocks)!=set(paths):
        raise ValueError('unexamined bypass')
    return nodes,decoded,by_id,records,clocks,changes,verified


def sample(p,t,support,wind,o,data,paths):
    nodes,decoded,by_id,records,clocks,detours,verified=attest(p,support,wind,o,data,paths)
    source=data['input']
    ends=source['endpoints']
    matrix,checks=full_graph(p,t,support,nodes,ends)
    potential=sampled(source,{k:v[0] for k,v in clocks.items()})
    candidates=data['owner']['candidateRoutes']
    assert len(candidates)==len(ends)*(len(ends)-1)//2
    table=[]
    for r in candidates:
        a,b=ends.index(r['fromEndpointId']),ends.index(r['toEndpointId'])
        full=candidate_path(nodes,by_id,decoded,r)
        row=support.path(full)
        keys=r['edgePathIds']
        steps=np.stack([clocks[key] for key in keys])
        if not (np.array_equal(row[0],np.bitwise_and.reduce(steps[:,0],axis=0)) and
                np.array_equal(row[1:],np.bitwise_or.reduce(steps[:,1:],axis=0))):
            raise ValueError('incompatible path clocks')
        current=unroll(row[0],support.count)
        sampleable=unroll(potential[a,b],support.count)
        direct=matrix[:,a,b]==3
        physicalPath=matrix[:,a,b]>0
        assert np.all(~current|sampleable) and np.all(~sampleable|physicalPath)
        assert np.all(~current|direct) if r['changes']==2 else r['changes']>2
        bank=[i for i,k in enumerate(keys) if by_id[k]['kind']=='landing']
        sea=[i for i,k in enumerate(keys) if by_id[k]['kind']=='sea']
        selected=lambda subset:unroll(np.bitwise_and.reduce(steps[subset,0],axis=0),support.count)
        water=selected(sea)
        ports=selected(bank)
        legs=unroll(steps[:,0],support.count).reshape(len(steps),4,support.n)
        phantom=legs.any(2).all(0)&~legs.all(0).any(1)
        assertion=support.observe(row)
        motion=directional(p,t,full,wind)
        table.append(dict(id=r['routeId'],km=r['km'],addresses=len(full),
          date=assertion,direction=motion,waterSteps=int(water.sum()),portSteps=int(ports.sum()),
          endsButNoLane=int((ports&~water).sum()),seaButNoApproach=int((water&~current).sum()),
          possibleBySampledLink=int(sampleable.sum()),sampledAlternative=int((sampleable&~current).sum()),
          missedBySurvey=int((physicalPath&~sampleable).sum()),requiresTransit=int((physicalPath&~direct).sum()),
          singleSailing=int(direct.sum()),possibleSteps=int(physicalPath.sum()),noPhysicalLink=int((~physicalPath).sum()),
          sameSeasonButNeverSimultaneous=int(phantom.sum())))
    assert len({r['id'] for r in table})==len(table)
    totals={k:sum(r[k] for r in table) for k in ('waterSteps','portSteps','endsButNoLane','seaButNoApproach',
           'possibleBySampledLink','sampledAlternative','missedBySurvey','requiresTransit','singleSailing',
           'possibleSteps','noPhysicalLink','sameSeasonButNeverSimultaneous')}
    ticks=sum(r['date']['count'] for r in table)
    total=support.count*len(candidates)
    assert total==ticks+totals['sampledAlternative']+totals['missedBySurvey']+totals['noPhysicalLink']
    out=dict(ports=len(source['ports']),movements=len(by_id),bypasses=len(detours),lines=len(paths),
             graphs=checks,reverse=verified,rootPairs=len(table),denominator=total,
             selectedOpenSteps=ticks,everOpen=sum(r['date']['count']>0 for r in table),
             fullYear=sum(r['date']['count']==support.count for r in table),
             allEndsButNotFull=sum(all(r['date']['endpoints']) and r['date']['count']<support.count for r in table),
             rainStepExposure=sum(r['date']['weatherSteps']['rain']['during'] for r in table),
             bypassReopens=sum(v['bypassOnlySteps'] for v in detours),blockedAlternatives=sum(v['noPhysicalBypass'] for v in detours),
             bypassClosure=sum(v['additionalClosedSteps'] for v in detours),
             maxSideWind=max((r['direction']['lateral'] for r in table),default=None),
             net=content(dict(all=matrix,reduced=potential)),**totals)
    return out,dict(edges=records,bypasses=detours,pairs=table),matrix


def run(p,q,record,repeat):
    m,x,o,w,bits=frozen(p,q,record,clock=True)
    seed=m['seed']
    prefix=q/'network'/m['mode']/str(seed)
    suffix=lambda item:Path(f'{prefix}-{item}')
    state=read(suffix('summary.json'))
    t=surface(p,x,o)
    cover=endpoint_coverage(p,t,o,w)
    inventory=read(suffix('cuts.json'))
    assert (state['physical']==record['id']==fingerprint(m)==inventory['identity'] and state['version']==VERSION and
            state['seed']==inventory['seed']==seed and state['inventory']==fingerprint(inventory) and
            cover==inventory['coverage'])
    root=(q/'repeat' if repeat else q)/m['mode']
    info,ledger=receipt(root/str(seed),m,o,w)
    obs=TimeSupport(t,m,o,w,bits,ledger)
    wind=prescribed_wind(p,m,o)
    report=dict(seed=seed,physical=record['id'],network=fingerprint(state),n=obs.n,modelSeconds=obs.dt,
                clock=fingerprint(info),contacts=obs.coasts(),wind=m['flow']['wind'],operatingCost=None,
                stormRate=None)
    dest=q/'sailing'/m['mode']
    dest.mkdir(exist_ok=True,parents=True)
    for name in ('linked','expanded'):
        raw=read(suffix(name+'.json'))
        if fingerprint(raw)!=state[name]['evidence'] or raw['input']['macroSeed']!=m['streams']['macroGeographySeed']:
            raise ValueError('different dependency evidence')
        paths=unpack(suffix(name+'.npz'))
        result,details,graph=sample(p,t,obs,wind,o,raw,paths)
        result.update(evidence=fingerprint(details))
        report[name]=result
        emit(dest/f'{seed}-{name}.json',details)
        save(dest/f'{seed}-{name}.npz',network=graph)
        print(seed,name,result['rootPairs'],result['selectedOpenSteps'],result['possibleSteps'],result['denominator'],flush=True)
    emit(dest/f'{seed}.json',report)
    return report


if __name__=='__main__':
    q=Path(sys.argv[1])
    p=Planet()
    rep={'repeat':True,'fresh':False}[sys.argv[2]]
    for file in sys.argv[3:]:
        for row in read(Path(file)):
            run(p,q,row,rep)
