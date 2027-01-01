"""Time-coincident access for every port, including the contacts outside the route sample."""
from pathlib import Path
import json
import sys
import numpy as np
from scipy.sparse.csgraph import dijkstra,connected_components
from scipy.sparse import csr_matrix
from approach import measure,reference,KEYS
from roots import ALL,snapshot,active,fingerprint,read
from ledger5 import content
from links5 import windows
from proof4 import unpack
from tiles import surface,N
from sphere import Planet
from shore_join import verify_ports


def coastal_roots(t):
    # Same choice of dry support as the previous network. All access components at once.
    inland=t.access[t.parent]
    dist=dijkstra(t.landNet,indices=np.unique(t.bank),min_only=True)
    order=np.lexsort((np.arange(len(dist)),-dist,inland))
    rank=order[(inland[order]>=0)&np.isfinite(dist[order])]
    labels,first=np.unique(inland[rank],return_index=True)
    if not np.array_equal(labels,np.unique(t.hinterland)):
        raise ValueError('unsourced core')
    roots=rank[first]
    ans=np.full(N,-1,dtype=np.int32)
    ans[labels]=roots
    return ans,dist


def contraction(t,p):
    # Verify connected fibres, signs and all cross-parent edges.
    u,v=t.parent[t.i],t.parent[t.j]
    mask=u==v
    g=csr_matrix((np.ones(int(mask.sum()),bool),(t.i[mask],t.j[mask])),shape=(len(t.parent),)*2)
    if connected_components(g,directed=False,return_labels=False)!=N or len(np.unique(t.parent))!=N:
        raise ValueError('disconnected refinement')
    def key(a,b):
        return np.unique(np.minimum(a,b).astype(np.int64)*N+np.maximum(a,b))
    if not (np.array_equal(key(u[~mask],v[~mask]),key(p.i,p.j)) and
            np.array_equal(t.z<=0,t.liquid[t.parent])):
        raise ValueError('loss of a parent boundary')


def registered(q,out,s,t):
    from roots import CONFIRMED
    b=next(r for r in read(Path(__file__).parent/'evidence'/'shore.json') if r['seed']==s)
    l=next(r for r in read(Path(__file__).parent/'evidence'/'locality.json') if r['seed']==s)
    src=read(out/f'{s}-contacts.json')
    rank=read(out/f'{s}-shore.json')
    local=read(out/f'{s}-local.json')
    chk=CONFIRMED[s]
    path=q/'network'/'cosine-1'
    summary=read(path/f'{s}-summary.json')
    inventory=read(path/f'{s}-cuts.json')
    geology=read(path/f'{s}-identity.json')
    if not (b['physical']==src['origin']==local['origin']==rank['origin']==chk['origin']==summary['physical']
         and b['records']==fingerprint(src) and l['source']==b['shore']==fingerprint(rank)==src['shore']
         and l['result']==fingerprint(local) and chk['survey']==fingerprint(summary)
         and summary['inventory']==fingerprint(inventory) and inventory['certificate']==fingerprint(geology)
         and t.flooded==0 and inventory['coverage']['ocean']==t.ocean):
        raise ValueError('missing or incompatible coast or chronology')
    bank=unpack(path/f'{s}-ports.npz')
    verify_ports(src['coastContacts'],bank)
    if not all(np.array_equal(bank[k],arr) for k,arr in [('pairs',t.portToken),('access',t.hinterland),
                                                         ('area',t.area),('sea',t.oceanId)]):
        raise ValueError('misaligned shores')
    return src,rank['groups'],local['groups'],{x['anchorCell'] for x in geology['continents']},bank


def labels(groups,t):
    mapping={(g['sea'],a):k for k,g in enumerate(groups) for a in g['members']}
    assert len(mapping)==sum(len(g['members']) for g in groups)
    return np.fromiter((mapping.get((h,a),-1) for h,a in zip(t.oceanId,t.area,strict=True)),int)


def time_ref(q,s):
    from roots import CONFIRMED
    actual=read(q/'sailing'/'cosine-1'/f'{s}.json')
    if not (CONFIRMED[s]['times']==fingerprint(actual) and CONFIRMED[s]['ledger']==actual['clock']):
        raise ValueError('unsynchronized contact evidence')
    return actual


def summary_table(rows,weights,dt):
    keys=list(KEYS)+['otherWithoutCore','openWithoutOther']
    fields=[(rows&(1<<k))!=0 for k in range(len(KEYS))]
    fields+=[fields[1]&~fields[6],fields[0]&~fields[1]]
    data={}
    for name,value in zip(keys,fields,strict=True):
        count=value.sum(1)
        data[name]=dict(steps=int(count@weights),ever=int(weights[count>0].sum()),
                        always=int(weights[count==value.shape[1]].sum()),
                        hours=float((count@weights)*(dt/3600.)))
    assert np.array_equal(fields[0],fields[1]|fields[-1])
    for stronger,weaker in [(6,1),(4,3),(3,1),(2,1),(7,6),(7,2),(5,0),(6,5),(1,0)]:
        assert not np.any(fields[stronger]&~fields[weaker])
    return data


def aggregate(entries,grid,idx,rank,local,roots,t,dt,n):
    out=[]
    for group in entries:
        rows=group['rows']
        k=np.unique(idx[rows])
        hours=np.bitwise_or.reduce(grid[k],axis=0)
        first=rows[0]
        def locate(col):
            hits=[g['id'] for g in col if g['sea']==t.oceanId[first] and t.area[first] in g['members']]
            if len(hits)>1:
                raise ValueError('ambiguous geographic membership')
            return hits[0] if hits else None
        a,b=locate(rank),locate(local)
        if a!=group['islandGroupId']:
            raise ValueError('mismatched spatial group')
        value=dict(coastalNodeId=group['coastalNodeId'],rank=a,local=b,
                   access=group['sourceAccess'],root=int(t.tokens[roots[group['sourceAccess']]]),
                   contactTable=group['trace'])
        for j,key in enumerate(KEYS):
            mask=(hours&(1<<j))!=0
            stats=windows(mask)
            stats.update(perSeason=mask.reshape(4,n).sum(1).tolist(),hours=float(stats['count']*(dt/3600.)))
            del stats['intervals']
            value[key]=stats
        out.append(value)
    return out


def at_clock(p,t,src,rank,local,main,bank,active_mask,n,dt):
    if active_mask.shape!=(4*n,N) or not np.isclose(dt*n,90*86400.,rtol=1.e-14,atol=0.):
        raise ValueError('incompatible coast clock')
    verify_ports(src['coastContacts'],bank)
    roots,_=coastal_roots(t)
    cores=roots[t.hinterland]
    assert np.all(cores>=0) and np.all(t.access[t.parent[cores]]==t.hinterland)
    fine=np.column_stack([t.bank,t.water,cores,t.area,np.isin(t.area,list(main)),labels(rank,t),labels(local,t)])
    macro=fine.copy()
    macro[:,:3]=t.parent[fine[:,:3]]
    # Each macro coast may have multiple refined faces. Count and preserve them all.
    first,idx,mults=np.unique(macro[:,:2],axis=0,return_index=True,return_inverse=True,return_counts=True)[1:]
    idx=idx.ravel()
    port=macro[first]
    if not np.array_equal(port[idx],macro):
        raise ValueError('contact collapse')
    grid=measure(p.i,p.j,t.liquid,port,active_mask).T.copy()
    check=np.unique([0,n-1,n,2*n-1,2*n,3*n-1,3*n,4*n-1,active_mask.sum(1).argmin()])
    for k in check:
        assert np.array_equal(reference(p.i,p.j,t.liquid,port,active_mask[k]),grid[:,k])
    for k in np.unique([0,active_mask.sum(1).argmin(),4*n-1]):
        comparison=reference(t.i,t.j,t.z<=0,fine,active_mask[k,t.parent])
        if not np.array_equal(comparison,grid[idx,k]):
            raise ValueError('loss of connectivity under contraction')
    if not np.array_equal((grid[idx,n-1::n].T&1)>0,bank['wet']):
        raise ValueError('landing at wrong time')
    counts=summary_table(grid,mults,dt)
    entries=aggregate(src['coastContacts'],grid,idx,rank,local,roots,t,dt,n)
    tags=dict(root=roots,contacts=port,link=idx,signals=grid)
    return tags,entries,counts,len(check)


def calculate(p,q,out,s):
    from roots import CONFIRMED
    m,x,obs,w,tick=snapshot(p,q,s,tick=True)
    t=surface(p,x,obs)
    contraction(t,p)
    src,rank,local,main,bank=registered(q,out,s,t)
    active_mask=active(tick,t.liquid)
    meta=time_ref(q,s)
    n=meta['n']
    dt=meta['modelSeconds']
    assert n==m['steps'] and dt==m['forcing']['seconds']
    tags,entries,counts,checks=at_clock(p,t,src,rank,local,main,bank,active_mask,n,dt)
    idx,port=tags['link'],tags['contacts']
    for ours,prev in [('ever','ever'),('always','always'),('steps','openSteps')]:
        assert counts['open'][ours]==meta['contacts'][prev]
    source=dict(seed=s,origin=CONFIRMED[s]['origin'],ledger=CONFIRMED[s]['ledger'],
                labels=list(KEYS),seconds=dt,steps=4*n,trace=content(tags),coasts=entries)
    np.savez_compressed(out/f'{s}-access.npz',**tags)
    (out/f'{s}-access.json').write_text(json.dumps(source,separators=(',',':'),allow_nan=False))
    result=dict(seed=s,origin=source['origin'],ledger=source['ledger'],record=fingerprint(source),
        seconds=dt,steps=4*n,checks=checks,ports=len(idx),macro=len(port),shorelines=len(entries),
        coastEver={k:sum(row[k]['count']>0 for row in entries) for k in KEYS},counts=counts)
    print(s,len(port),len(entries),counts['openWithoutOther']['ever'],counts['otherWithoutCore']['ever'],
          file=sys.stderr,flush=True)
    return result


if __name__=='__main__':
    p=Planet()
    q,out=map(Path,sys.argv[1:3])
    cases=tuple(map(int,sys.argv[3:])) or ALL
    print(json.dumps([calculate(p,q,out,s) for s in cases],indent=1,allow_nan=False))
