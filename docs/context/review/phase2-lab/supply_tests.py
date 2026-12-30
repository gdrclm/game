"""Every simultaneous alternative on small graphs, independent per-step shortest paths."""
import json
import numpy as np
from axis_tests import exact
from axis_search import CalendarSearch,cost_graph
from supply_search import unique_states,cover,VERSION


def run():
    report=dict(version=VERSION)
    checks=branches=possible=same=0
    def trial(s,a,src,goals):
        nonlocal checks,branches,possible,same
        states=unique_states(a)
        ref=np.array([[exact(s,src,g,m) for g in goals] for m in states.active])
        live=np.isfinite(ref)
        rows,label,cuts=cover(s,states,src,goals,live)
        best=np.full(len(states.active),np.inf)
        terminal=np.full(len(best),-1)
        for k,(g,cost,path) in enumerate(rows):
            use=label==k
            assert np.any(use)
            assert path[0]==src and path[-1]==goals[g]
            assert states.active[use][:,s.parent[path]].all()
            assert np.isclose(cost,ref[use,g],atol=1.e-13,rtol=1.e-12).all()
            assert len(np.unique(path))==len(path)
            best[use]=cost
            terminal[use]=goals[g]
        assert np.array_equal(label>=0,live.any(1))
        np.testing.assert_allclose(best,ref.min(1),atol=1.e-13,rtol=1.e-12)
        branches+=cuts
        checks+=len(a)
        possible+=int((label[states.index]>=0).sum())
        same+=int((terminal[states.index]==src).sum())
        return best[states.index],terminal[states.index],live
    p=np.arange(5)
    i,j=np.array([0,1,2,0,4]),np.array([1,2,3,4,3])
    g=cost_graph(p,i,j,np.array([1.,1.,1.,2.,3.]),np.ones(5),np.zeros(5),1.)
    a=np.array([[1,1,0,1,1],[1,0,1,1,1],[1,0,1,1,1],[1,1,1,0,0],[0,1,1,1,1]],bool)
    s=CalendarSearch(g,p,a)
    z,t,l=trial(s,a,0,[3])
    assert z[:3].tolist()==[5.,5.,5.] and np.isinf(z[3:]).all() and branches
    z0=exact(s,0,3,a.any(0))
    assert z0==3.
    r,_,_=trial(s,a,3,[0])
    assert np.array_equal(z,r)
    report.update(falseUnion=z0,physical=z[0],parts=branches,unreachable=int(np.isinf(z).sum()))
    # Block the alternate bank, then restore it. A fabricated positive membership must fail.
    cut=a.copy()
    cut[:,4]=False
    assert np.isinf(trial(s,cut,0,[3])[0]).all()
    np.testing.assert_array_equal(trial(s,a,0,[3])[0],z)
    rng=np.random.default_rng(19609)
    for n in (3,5,11,19,29):
        for k in range(5):
            n_sites=rng.integers(2,n+1)
            p0=np.r_[np.arange(n_sites),rng.integers(0,n_sites,n-n_sites)]
            u,v=np.triu_indices(n,1)
            take=(v==u+1)|(rng.random(len(u))<2/n)
            x=rng.random((8,n_sites))<.64
            x=np.concatenate((x,x[:3],np.ones((1,n_sites),bool),np.zeros((1,n_sites),bool)))
            km=rng.uniform(.25,10,take.sum())
            density=rng.uniform(.1,2,n_sites)
            fee=rng.uniform(0.,.25,take.sum())
            def graph(u,v):
                return CalendarSearch(cost_graph(p0,u,v,km,density,fee,4.),p0,x)
            f=graph(u[take],v[take])
            b=graph(v[take],u[take])
            for start in range(min(n,7)):
                goals=rng.choice(n,size=min(n,4),replace=False)
                first,idx,_=trial(f,x,start,goals)
                opposite,idy,_=trial(b,x[::-1],start,goals[::-1])
                assert np.array_equal(first,opposite[::-1]) and np.array_equal(idx,idy[::-1])
    bad=[]
    q=unique_states(a)
    for label,fun in {'array kind':lambda:unique_states(a.astype(int)),
             'no time':lambda:unique_states(a[:0]),
             'no site':lambda:unique_states(a[:,:0]),
             'foreign terminal':lambda:cover(s,q,0,[5],l),
             'foreign start':lambda:cover(s,q,-1,[3],l),
             'duplicate':lambda:cover(s,q,0,[3,3],np.tile(l,2)),
             'no recipient':lambda:cover(s,q,0,[],l[:,:0]),
             'incomplete':lambda:cover(s,q,0,[3],l[:-1]),
             'nonboolean':lambda:cover(s,q,0,[3],l.astype(int)),
             'impossible route':lambda:cover(s,unique_states(cut),0,[3],l)}.items():
        try:
            fun()
        except ValueError:
            bad.append(label)
        else:
            raise AssertionError(label)
    assert 0<same<possible<checks
    return dict(**report,checks=checks,finite=possible,self=same,branches=branches,rejected=bad)


if __name__=='__main__':
    print(json.dumps(run(),indent=1,allow_nan=False))
