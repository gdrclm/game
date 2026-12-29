"""Compare with a completely rebuilt graph for each cut. No chosen world or role."""
import json
from itertools import product
import numpy as np
from cut_clock import independent,measure


def tests():
    # Two banks on a toric strip. The same terminal may be cut, or the
    # surviving dry contact may use the water on the other side of the strip.
    gen=np.random.default_rng(321)
    examined=0
    outcomes=np.zeros(16,np.int64)
    for n in (4,6,13):
        nodes=np.arange(n*n).reshape(n,n)
        adj=np.stack([np.roll(nodes,k,d) for d in (0,1) for k in (-1,1)],axis=2).reshape(-1,4)
        wet=(np.arange(n*n)%n)%2==0
        active=gen.random((12,n*n))<.72
        active[0]=True
        active[-1]=False
        bank=np.flatnonzero(~wet)
        contacts=np.array([[u,w] for u in bank for w in adj[u] if wet[w]])
        queries=[]
        for k in range(31):
            (u,x),(v,y)=contacts[gen.choice(len(contacts),2,replace=False)]
            queries.append([gen.choice(bank),gen.choice(bank),u,x,y,v])
        links=np.array(queries)
        cuts=[[a] for a in np.flatnonzero(wet)]
        cuts.extend([list(nodes[:,j]) for j in range(0,n,2)])
        cuts.append(list(np.flatnonzero(wet)))
        observed=measure(adj,wet,active,links,cuts)
        outcomes+=np.bincount(observed.ravel(),minlength=16)
        for i,j in product(range(len(active)),range(len(cuts)+1)):
            orig=independent(adj,wet,active[i],links,cuts[j-1] if j else [])
            assert np.array_equal(observed[i,j],orig)
            examined+=len(links)
        order=gen.permutation(len(cuts))
        rev=measure(adj[:,::-1],wet,active[::-1],links[:,[1,0,5,4,3,2]],[cuts[j][::-1] for j in order])
        assert np.array_equal(rev[::-1],observed[:,np.r_[0,order+1]])
    assert outcomes[[0,1,4,5,7,8,9]].min()>0
    bad=[]
    cases={'dry':[[1]],'duplicate':[[2,2]],'missing':[[]],'foreign':[[n*n]],'type':[[1.0]]}
    for k,z in cases.items():
        try:
            measure(adj,wet,active,links,z)
        except ValueError:
            bad.append(k)
        else:
            raise AssertionError(k)
    alt=links.copy()
    alt[0,2]=1
    alt[0,3]=n*2
    for k,z in [('false port',alt),('bad node',links[:,:4])]:
        try:
            measure(adj,wet,active,z,cuts)
        except ValueError:
            bad.append(k)
        else:
            raise AssertionError(k)
    return dict(examined=examined,outcomes=outcomes.tolist(),reversed=examined,rejected=bad)


if __name__=='__main__':
    print(json.dumps(tests(),indent=1))
