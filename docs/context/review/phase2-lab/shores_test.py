"""Independent per-source shortest path on a small directed graph, plus labelled negative tests."""
import json
import numpy as np
from scipy.sparse.csgraph import floyd_warshall
from shores import Mesh,clusters,connections,overlaps,compare


def world(body,sea,edges):
    i,j,d=zip(*edges)
    return Mesh(np.arange(len(body)),np.array(body),np.array(sea),np.array(i),np.array(j),np.array(d,float))


def expected(t,mainland,scale=.5):
    n=len(t.body)
    a=np.full((n,n),np.inf)
    np.fill_diagonal(a,0)
    for i,j,cost in zip(t.i,t.j,t.km,strict=True):
        if t.sea[i]>=0 and t.sea[j]>=0:
            a[i,j]=a[j,i]=cost
    dist=floyd_warshall(a,directed=False)
    shore,sea,span=t.contacts()
    result={}
    for v,w,d in zip(shore,sea,span,strict=True):
        if t.body[v] in mainland:
            continue
        key=(int(t.sea[w]),int(t.body[v]))
        for z,h,c in zip(shore,sea,span,strict=True):
            if t.body[v]==t.body[z] or not np.isfinite(dist[w,h]):
                continue
            end=int(t.body[z])
            vals=result.setdefault(key,{})
            vals[end]=min(vals.get(end,np.inf),dist[w,h]+(d+c)*scale)
    return {(*k,end):float(cost) for k,m in result.items() for end,cost in m.items() if cost==min(m.values())}


def verify(t,mainland):
    for scale in (.5,1.):
        rows=t.distance(mainland,endpoint=scale)
        assert {(r['sea'],r['a'],r['b']):r['km'] for r in rows}==expected(t,mainland,scale)
    return t.distance(mainland)


def reject(call):
    try:
        call()
    except ValueError:
        return
    raise AssertionError('not rejected')


def test():
    # 0 mainland, 1..4 islands. The small body 2 has different shores in two basins.
    label=[0,1,2,3,4,-1,-1,-1,-1,-1]
    sea=[-1]*5+[5,5,5,5,9]
    edges=[(0,5,1),(1,5,1),(1,6,1),(2,6,1),(2,7,1),(3,8,1),(2,9,1),(4,9,1),
           (5,6,1),(6,7,1),(7,8,1)]
    a=world(label,sea,edges)
    v=verify(a,{0})
    assert connections(v)=={(5,1,0),(5,1,2),(5,2,1),(5,3,2),(9,2,4),(9,4,2)}
    groups=clusters(v,{0})
    assert [r['members'] for r in groups]==[[1,2,3],[2,4]]
    assert [r['members'] for r in clusters(v,{0},mutual=True)]==[[1,2],[2,4]]
    ids={'A':[dict(id='A/synthetic',anchors=[1,4])],'B':[]}
    assert [r['intersections'][0]['common'] for r in overlaps(groups,ids)]==[[1],[4]]
    assert all(not r['intersections'] for r in overlaps(groups,{'A':[],'B':[]}))
    assert v==verify(world(label,sea,edges[::-1]),{0})
    # Broken channel: 3 now faces no other land in its own water.
    other=world(label,sea[:8]+[8,9],edges[:-1])
    v2=verify(other,{0})
    assert compare(v,v2)['lost']==1 and (5,3,2) not in connections(v2)
    assert connections(verify(world(label,sea,edges),{0}))==connections(v)
    # An ocean cannot jump the mainland through a virtual coast node.
    u=world([0,1,2,-1,-1,-1],[-1,-1,-1,3,3,3],
        [(0,3,1),(0,5,1),(1,3,2),(2,5,2),(3,4,4),(4,5,4)])
    assert not clusters(verify(u,{0}),{0})
    reject(lambda:world(label,sea,edges+[edges[0]]).distance({0}))
    reject(lambda:world(label,sea,edges+[(5,9,1)]).distance({0}))
    reject(lambda:world(label,sea,edges+[(1,7,-1)]).distance({0}))
    reject(lambda:overlaps(groups,dict(A=ids['A'],B=ids['A'])))
    # Isolated singleton water, equal-distance coasts, no shared land bridge.
    triple=world([0,1,2,-1],[-1,-1,-1,3],[(0,3,1),(1,3,1),(2,3,1)])
    assert len(verify(triple,set()))==6
    print(json.dumps(dict(independent='Floyd-Warshall',grouped=groups,cut=compare(v,v2),
        equalPeers=6,duplicate=True,foreignSea=True,invalidKm=True,duplicateFamily=True),indent=1))


if __name__=='__main__':
    test()
