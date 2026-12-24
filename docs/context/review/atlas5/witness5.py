"""Find and verify actual time-compatible alternatives without changing the historical survey."""
from pathlib import Path
import sys
import numpy as np
from lab5 import VERSION
from certified5 import frozen
from replay5 import receipt
from simulation import save,emit,Planet,N
from proof4 import fingerprint,read,unpack
from tiles import surface,symmetric
from ledger5 import content
from network5 import endpoint_coverage
from links5 import physical,reference,windows
from exposure5 import TimeSupport,unroll,pack,prescribed_wind,directional,coastal
from sailing5 import node_tokens,sampled
from search4 import Navigator,check_length


def filter_pairs(a,b,from_,to_,size):
    key=lambda x,y:np.minimum(x,y).astype(np.int64)*size+np.maximum(x,y)
    return np.isin(key(a,b),key(from_,to_))


class Support:
    def __init__(self,p,t,ports,hubs):
        self.t,self.hubs=t,hubs
        self.land=~t.liquid
        self.points=t.parent[hubs]
        self.allPorts=ports is None
        a,b=p.i,p.j
        i,j=t.i,t.j
        macro=self.land[a]==self.land[b]
        full=self.land[t.parent[i]]==self.land[t.parent[j]]
        if ports is not None:
            c,d=t.bank[ports],t.water[ports]
            allowed=filter_pairs(i,j,c,d,len(t.parent))
            if allowed.sum()!=len(ports):
                raise ValueError('missing or duplicated access')
            full|=allowed
            macro|=filter_pairs(a,b,t.parent[c],t.parent[d],N)
        else:
            macro[:]=True
            full[:]=True
        self.a,self.b=a[macro],b[macro]
        self.movement=symmetric(len(t.parent),i[full],j[full],t.km[full])
        self.navigator=Navigator(t,self.movement)
        self.attempts=0

    def links(self,mask):
        return physical(self.a,self.b,self.land,self.points,mask)

    def exists(self,a,b,active):
        self.attempts+=1
        return bool(self.links(active[None,:])[0,a,b])

    def path(self,a,b,active):
        distance,path=self.navigator.go(self.hubs[a],self.hubs[b],np.flatnonzero(~active),
                                        control=self.navigator.calls==0)
        if distance is None:
            raise ValueError('connected macro support lacks a physical path')
        return float(distance),path


def intersection(columns,needed):
    if not needed.any():
        raise ValueError('empty mask')
    requested=pack(needed)
    used=np.flatnonzero(requested)
    return np.all((columns[:,used]&requested[used])==requested[used],axis=1)


def longest_prefix(scope,clock,a,b,needed):
    # All required instants of the prefix share one realizable path. Monotone
    # feasibility under intersection permits binary search, never a trial quota.
    ids=np.flatnonzero(needed)
    def common(k):
        mask=needed.copy()
        mask[ids[k-1]+1:]=False
        return intersection(clock.columns,mask)
    if not len(ids):
        raise ValueError('no shortfall')
    active=common(len(ids))
    if scope.exists(a,b,active):
        return active,ids
    lo,hi=1,len(ids)
    while hi-lo>1:
        k=(hi+lo)//2
        if scope.exists(a,b,common(k)):
            lo=k
        else:
            hi=k
    active=common(lo)
    assert scope.exists(a,b,active)
    return active,ids[:lo]


def witness(p,scope,clock,wind,a,b,shortfall,target):
    t=scope.t
    left=shortfall.copy()
    rows=[]
    while left.any():
        common,ids=longest_prefix(scope,clock,a,b,left)
        km,path=scope.path(a,b,common)
        parents=t.parent[path]
        crossings=np.flatnonzero(np.diff(scope.land[parents]))
        if len(crossings)<2 or len(crossings)%2:
            raise ValueError('access does not span two coasts')
        availability=clock.path(path)
        active=unroll(availability[0],clock.count)
        if not (active[ids].all() and np.all(~active|target)):
            raise ValueError('failed schedule')
        used=left&active
        if not used.any():
            raise ValueError('no step explained')
        left&=~active
        title=('all' if scope.allPorts else 'fixed')+f'_{a}_{b}_{len(rows)}'
        tokens=t.tokens[path]
        bounds=np.r_[0,crossings+1,len(path)]
        visited=[np.unique(t.body[parents[l:r]]) for l,r in zip(bounds[:-1:2],bounds[1::2],strict=True)]
        assert all(len(group)==1 and group[0]>=0 for group in visited)
        via=[int(q[0]) for q in visited[1:-1]]
        row=dict(name=title,lengthKm=km,commonFirst=int(ids[0]),commonCount=len(ids),
                 direction=directional(p,t,path,wind),served=windows(used),
                 possible=clock.observe(availability),intermediateBodies=via,
                 landings=np.stack([tokens[crossings],tokens[crossings+1]],axis=1).tolist(),
                 addresses=content({'tokens':tokens}))
        rows.append((row,tokens))
    return rows


def recover(p,t,obs,wind,data,paths,proof,matrix,details):
    source=data['input']
    nodes=node_tokens(t,source)
    ends=source['endpoints']
    hubs=t.address([nodes[node] for node in ends])
    ports=np.array([v['port'] for v in source['ports']],int)
    original={r['id']:obs.path(t.address(paths[r['id']]))[0] for r in source['physical']}
    selected=sampled(source,original)
    if content(dict(all=matrix,reduced=selected))!=proof['net'] or fingerprint(details)!=proof['evidence']:
        raise ValueError('incompatible physical survey')
    fixed=Support(p,t,ports,hubs)
    free=Support(p,t,None,hubs)
    partial=fixed.links(obs.active)
    for k in (0,obs.n,obs.count-1):
        assert np.array_equal(partial[k],reference(fixed.a,fixed.b,fixed.land,
                              fixed.points,obs.active[k]))
    results=[]
    lines={}
    for route,statement in zip(data['owner']['candidateRoutes'],details['pairs'],strict=True):
        assert statement['id']==route['routeId']
        a=ends.index(route['fromEndpointId'])
        b=ends.index(route['toEndpointId'])
        opened=unroll(selected[a,b],obs.count)
        same=partial[:,a,b]>0
        total=matrix[:,a,b]>0
        assert np.all(~opened|same) and np.all(~same|total)
        missing=total&~opened
        assert int(missing.sum())==statement['missedBySurvey']
        if not missing.any():
            continue
        tracks=[]
        for scope,needed,available in [(fixed,same&missing,same),(free,~same&missing,total)]:
            found=witness(p,scope,obs,wind,a,b,needed,available)
            if sum(v['served']['count'] for v,_ in found)!=int(needed.sum()):
                raise ValueError('incomplete survey')
            # Re-read each exact token path, including every medium transition.
            for row,tokens in found:
                path=t.address(tokens)
                assert path[0]==hubs[a] and path[-1]==hubs[b]
                used=np.zeros(obs.count,bool)
                for start,end in row['served']['intervals']:
                    used[start:end]=True
                merged=intersection(obs.columns,used)
                check_length(t,scope.movement,path,row['lengthKm'],~merged)
                assert np.all(~used|needed)
                tracks.append(row)
                assert row['name'] not in lines
                lines[row['name']]=tokens
        results.append(dict(id=route['routeId'],first=nodes[ends[a]],last=nodes[ends[b]],
                   newTrajectory=int((same&missing).sum()),otherCoast=int((~same&missing).sum()),
                   alternatives=tracks))
    old=sum(r['newTrajectory'] for r in results)
    new=sum(r['otherCoast'] for r in results)
    assert old+new==proof['missedBySurvey']
    summary=dict(pairs=len(results),trajectories=len(lines),covered=old+new,
             rerouted=old,otherCoasts=new,remaining=proof['missedBySurvey']-(old+new),
             scopeChecks=fixed.attempts+free.attempts,bodiesWithTransit=sum(
               bool(r['intermediateBodies']) for w in results for r in w['alternatives']),
             paths=content(lines),details=fingerprint(results))
    return summary,results,lines


def run(p,q,record,repeat):
    m,x,o,w,bits=frozen(p,q,record,clock=True)
    seed=m['seed']
    base=q/'network'/m['mode']
    state=read(base/f'{seed}-summary.json')
    t=surface(p,x,o)
    cover=endpoint_coverage(p,t,o,w)
    assert cover==read(base/f'{seed}-cuts.json')['coverage']
    root=(q/'repeat' if repeat else q)/m['mode']
    info,ledger=receipt(root/str(seed),m,o,w)
    obs=TimeSupport(t,m,o,w,bits,ledger)
    wind=prescribed_wind(p,m,o)
    observed=q/'sailing'/m['mode']
    summary=read(observed/f'{seed}.json')
    assert summary['network']==fingerprint(state) and summary['physical']==fingerprint(m)
    assert summary['clock']==fingerprint(info) and summary['contacts']==obs.coasts()
    report=dict(seed=seed,physical=fingerprint(m),time=fingerprint(summary))
    dest=q/'witness'/m['mode']
    dest.mkdir(exist_ok=True,parents=True)
    for name in ('linked','expanded'):
        file=f'{seed}-{name}'
        data=read(base/(file+'.json'))
        if fingerprint(data)!=state[name]['evidence']:
            raise ValueError('incompatible path inventory')
        paths=unpack(base/(file+'.npz'))
        table=unpack(observed/(file+'.npz'))['network']
        details=read(observed/(file+'.json'))
        result,rows,lines=recover(p,t,obs,wind,data,paths,summary[name],table,details)
        report[name]=result
        emit(dest/(file+'.json'),rows)
        save(dest/(file+'.npz'),**lines)
        print(seed,name,result['covered'],result['rerouted'],result['otherCoasts'],result['trajectories'],flush=True)
    emit(dest/f'{seed}.json',report)
    return report


if __name__=='__main__':
    q=Path(sys.argv[1])
    p=Planet()
    rep={'repeat':True,'fresh':False}[sys.argv[2]]
    for file in sys.argv[3:]:
        for row in read(Path(file)):
            run(p,q,row,rep)
