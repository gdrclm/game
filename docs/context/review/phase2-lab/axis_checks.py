"""Tiny topologies, including the boundary between machine words and temporal incompatibility."""
from axis_reach import reach,check,frontier
from links5 import physical
import numpy as np
import json


def trials():
    # Two water bodies, a dry transfer, one intermittently dry shortcut and a disconnected core.
    a=np.array([0,1,2,3,4,5,6,0,8,9])
    b=np.array([1,2,3,4,5,6,7,8,6,10])
    wet=np.isin(np.arange(11),[1,2,4,5,7])
    h=np.array([0,3,6,9])
    state=np.ones((7,len(wet)),bool)
    state[0,8]=False
    state[1,[4,8]]=False
    state[2,2]=False
    state[3,[0,7]]=False
    state[4,[2,8]]=False
    state[5,3]=False
    actual=reach(a,b,wet,h,state)
    # When dry supports join, both can also reach the same water body.
    assert list(actual[:,0,2])==[1,0,7,0,0,7,7]
    assert not actual[:,:-1,-1].any()
    assert np.array_equal(actual,np.stack([check(a,b,wet,h,t) for t in state]))
    assert np.array_equal(actual&3,physical(a,b,~wet,h,state))
    # A union-only route never opens. Keeping contact counts fixed, align two windows.
    ab=state[[1,4]]
    assert reach(a,b,wet,h,ab.any(0,keepdims=True))[0,0,2]==1
    assert not reach(a,b,wet,h,ab)[:,0,2].any()
    sync=ab.copy()
    sync[:,4]=ab[::-1,4]
    assert np.array_equal(sync.sum(0),ab.sum(0))
    assert list(reach(a,b,wet,h,sync)[:,0,2])==[1,0]
    spans=[]
    for n in (1,31,32,33,63,64,65,127,128,129,193):
        bank=np.arange(n)
        sea=np.full(n,n)
        sign=np.arange(n+1)==n
        opened=np.ones((5,n+1),bool)
        opened[1,-1]=False
        opened[2,::3]=False
        opened[3,1::2]=False
        opened[4,0]=False
        actual=reach(bank,sea,sign,bank,opened)
        assert np.array_equal(actual,np.stack([check(bank,sea,sign,bank,v) for v in opened]))
        spans.append(n)
    # Exercise binary masks of different widths and compare subset pruning to direct containment.
    random=np.random.default_rng(0)
    count=0
    for w in (1,4,7,8,9,127):
        for z in (1,4,22):
            m=random.integers(0,2,(z,w),dtype=np.uint8).astype(bool)
            q,_=frontier(m)
            retain=set(q)
            for j,row in enumerate(m):
                strict=any(np.all(t>=row) and np.any(t>row) for t in m)
                identical=any(np.array_equal(t,row) for t in m[:j])
                assert (j in retain)==(not strict and not identical)
                assert np.all(row<=m[q[j]])
            count+=1
    tested=[]
    for k,seq in [('duplicate',(a,b,wet,h[[0,0]],state)),('wet core',(a,b,wet,np.array([4]),state)),
         ('missing',(a,b,wet,h,state[:0])),('foreign',(a,b+1,wet,h,state)),('loop',(a,a,wet,h,state)),
         ('type',(a,b,wet,h,state.astype(int))),('holes',(a,b[:-1],wet,h,state))]:
        try:
            reach(*seq)
        except ValueError:
            tested.append(k)
        else:
            raise AssertionError(k)
    return dict(sizes=spans,frontiers=count,reject=tested,opposed=0,aligned=1)


if __name__=='__main__':
    print(json.dumps(trials(),allow_nan=False,indent=1))
