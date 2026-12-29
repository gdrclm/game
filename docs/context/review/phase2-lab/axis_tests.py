"""Deterministic synthetic controls, with an exhaustive independent oracle."""
from itertools import combinations
import json
import numpy as np
from scipy.sparse import csr_matrix
from scipy.sparse.csgraph import dijkstra
from axis_search import CalendarSearch,cost_graph
from axis_reach import frontier


def exact(search,i,j,mask,blocked=()):
    p=search.parent
    take=mask.copy()
    take[list(blocked)]=False
    use=take[p]
    if not use[i] or not use[j]:
        return np.inf
    g=search.graph.tocoo()
    ok=use[g.row]&use[g.col]
    h=csr_matrix((g.data[ok],(g.row[ok],g.col[ok])),shape=g.shape)
    return dijkstra(h,indices=i)[j]


def trials():
    d={}
    # The most tempting path uses two banks that never open together.
    i=np.array([0,1,2,0,4])
    j=np.array([1,2,3,4,3])
    p=np.arange(5)
    g=cost_graph(p,i,j,np.array([1.,1.,1.,2.,3.]),np.ones(5),np.zeros(5),1.)
    active=np.array([[1,1,0,1,1],[1,0,1,1,1]],bool)
    solver=CalendarSearch(g,p,active)
    d['union']=solver.one(0,3,active.any(0))[0]
    q,y=solver.solve(0,3)
    assert d['union']==3 and q==5 and y.tolist()==[0,4,3]
    assert solver.partitions>0 and solver.solve(0,3,[4])[1] is None
    d['coincident']=q
    d['closed']=None
    # A bank toll occurs once regardless of dry and wet subdivisions.
    lengths=[]
    for n in (1,2,3,8,128):
        a=np.arange(2*n)
        ref=2.7
        k=np.full(a.size,1./n)
        den=np.linspace(.5,1.,2*n+1)
        charge=np.zeros_like(k)
        charge[n]=.441
        h=cost_graph(np.arange(a.size+1),a,a+1,k,den,charge,ref)
        cost=dijkstra(h,indices=0)[-1]
        assert abs(cost-(1.5/ref+.441))<1.e-14
        lengths.append(float(cost))
    d['subdivisions']=lengths
    r=np.random.default_rng(120)
    checked=split=passed=0
    for n in (4,9,13,19,26):
        for attempt in range(5):
            size=r.integers(3,n+1)
            parent=np.r_[np.arange(size),r.integers(0,size,n-size)]
            a,b=np.triu_indices(n,1)
            use=(b==a+1)|(r.random(len(a))<1/n)
            g=cost_graph(parent,a[use],b[use],r.uniform(.1,9,use.sum()),r.uniform(.2,2,size),
                         r.uniform(0,.2,use.sum()),5.)
            full=r.random((7,size))<.57
            live=full[np.unique(frontier(full)[0])]
            chart=CalendarSearch(g,parent,live)
            for src,dst in combinations(r.choice(n,min(n,7),replace=False),2):
                for block in ([],[r.integers(size)]):
                    ref=min(exact(chart,src,dst,t,block) for t in full)
                    value,path=chart.solve(src,dst,block)
                    rev,other=chart.solve(dst,src,block)
                    assert np.isclose(ref,value,atol=1e-14,rtol=1.e-12)
                    assert np.isclose(ref,rev,atol=1e-14,rtol=1.e-12)
                    assert (path is None)==(other is None)==np.isinf(ref)
                    if path is not None:
                        assert full[:,parent[path]].all(1).any()
                        assert np.isclose(g[path[:-1],path[1:]].sum(),value)
                        passed+=1
                    checked+=1
            split+=chart.partitions
    assert split>0
    d.update(queries=checked,finite=passed,branches=split,reverse=checked)
    bad={'endpoint':lambda:solver.solve(1,5),'source':lambda:solver.solve(-1,2),
        'repeat':lambda:solver.solve(0,0),'mask':lambda:solver.one(0,3,active[0].astype(int)),
        'cut':lambda:solver.solve(0,3,[5]),'fake':lambda:CalendarSearch(h,p,active),
        'negative':lambda:cost_graph(p,i,j,np.ones(5),np.ones(5),-np.ones(5),1.),
        'missing':lambda:cost_graph(p,i,j,np.full(5,np.nan),np.ones(5),np.ones(5),1.)}
    for key,call in bad.items():
        try:
            call()
        except ValueError:
            continue
        raise AssertionError(key)
    d['rejected']=list(bad)
    return d


if __name__=='__main__':
    print(json.dumps(trials(),indent=1,allow_nan=False))
