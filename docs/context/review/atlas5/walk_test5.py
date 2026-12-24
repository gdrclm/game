"""Regression fixtures for simultaneous access, never used in generated worlds."""
import json
import numpy as np
from lab5 import VERSION
from ledger5 import NAMES
from ledger_test5 import reject
from reach5 import Search,sources,observe,time_counts
from walk5 import N
from sphere import Planet


def check():
    p=Planet()
    graph=Search(p)
    layer=np.zeros((len(NAMES),N),bool)
    dry=np.zeros(N,bool)
    dry[7000:7010]=True
    warm,flood,sea,lake,flow,new=layer
    warm[dry]=True
    # A distant source is present only while the bridge is underwater.
    flood[7003]=True
    warm[7003]=False
    flow[7000]=new[7000]=True
    wet=layer.copy()
    a,km=graph.step(dry,wet,True)
    assert a[5].sum()==a[7].sum()==3
    assert np.isinf(km[0][7006]) and km[0][7000]==0
    flood[7003]=False
    flow[7000]=new[7000]=False
    clear=layer.copy()
    b,_=graph.step(dry,clear,True)
    assert not b[5].any()
    # Taking the clear endpoint and the earlier flow spuriously joins the two.
    hypothetical=clear.copy()
    hypothetical[4:]=wet[4:]
    c,_=graph.step(dry,hypothetical,True)
    assert c[5].sum()==10
    ticks=np.packbits(np.stack([wet,clear]*4),axis=-1,bitorder='little')
    counts,dist,tests=observe(p,dry,ticks,2)
    assert not counts['network'][:,7006].any() and np.isinf(dist['network'][:,7006]).all()
    assert np.all(counts['newPath'][:,7002]==1)
    # No dry shore until a neighboring address is uncovered.
    flood[dry]=lake[dry]=True
    warm[dry]=True
    assert not graph.step(dry,layer,True)[0][5].any()
    flood[7008]=lake[7008]=False
    bank,lengths=graph.step(dry,layer,True)
    assert bank[1].sum()==1 and bank[3].sum()==1 and lengths[0][7008]>0
    assert not bank[7].any()
    bad=0
    for bit,index in [(2,7002),(0,7003),(5,7008),(1,27000),(3,7006)]:
        other=layer.copy()
        other[bit,index]=~other[bit,index]
        bad+=reject(lambda:sources(dry,other))
    bad+=reject(lambda:graph.walk.distance(dry,dry,dry))
    bad+=reject(lambda:graph.walk.distance(dry,dry[:-1],lake))
    bad+=reject(lambda:observe(p,dry,ticks[:-1],2))
    # Compare independently on closed-chart seams, corners and duplicated faces.
    ids=np.arange(N)
    for stride in [1,2,7,23,99]:
        flag=np.zeros_like(layer)
        mask=(ids%stride!=0)
        flag[0]=True
        flag[1]=flag[3]=mask&(ids%37==0)
        flag[4]=mask&~flag[1]&(ids%41==0)
        flag[5]=flag[4]&(ids%13==0)
        graph.step(mask,flag,True)
    repeat=graph.step(dry,wet,True)[1]
    assert np.array_equal(repeat[0],km[0]) and np.array_equal(repeat[1],km[1])
    # A true stream on the first step cannot count as confirmed external renewal.
    first=np.zeros_like(counts['movement'],bool)
    first[:,7000]=True
    recession={**counts,'newLocal':np.zeros_like(counts['newLocal']),'newPath':np.zeros_like(counts['newPath'])}
    r=time_counts(recession,first,2)
    assert r['initialMoving']==r['windowsOnlyInitial']==4 and r['laterMovingWithoutProof']==0
    assert r['counts']['newPath']['perennial'] is None
    bad+=reject(lambda:time_counts(counts,first,2))
    bad+=reject(lambda:time_counts(recession,first,1))
    return dict(initialOnly=r['windowsOnlyInitial'],controlled=[int(v[5].sum()) for v in (a,b,c)],negative=bad,edges=len(p.i),
                shortest=graph.checked+tests['reference'],maxErrorKm=max(graph.error,tests['maxErrorKm']),
                recovered=True,simultaneous=True,isolatedLake=True)


if __name__=='__main__':
    print(json.dumps(check(),allow_nan=False,indent=1))
