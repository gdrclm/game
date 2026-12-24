"""Damaged supports, closure witnesses, local wind and time-intersection fixtures."""
import json
from types import SimpleNamespace
import numpy as np
from lab5 import VERSION
from links5 import tests,windows
from ledger_test5 import reject
from exposure5 import pack,unroll,bitrows,directional
from sailing5 import sampled,candidate_path
from witness5 import intersection,longest_prefix
from sphere import Planet


def check():
    controls=tests()
    # Synthetic timing: the direct lane and longer two-leg alternative never open together.
    # A missing transfer is a real outage, even with both terminals open at some point.
    src=dict(physical=[
        dict(a='left',b='right',id='main'),dict(a='left',b='shore',id='first'),
        dict(a='right',b='shore',id='last')],endpoints=['left','right'])
    immediate=np.array([True,False,False,False,True])
    a=np.array([False,True,True,False,False])
    b=np.array([False,True,False,True,False])
    direct={'main':pack(immediate),'first':pack(a),'last':pack(b)}
    link=sampled(src,direct)
    assert np.array_equal(unroll(link[0,1],5),immediate|(a&b))
    assert unroll(link[0,1],5).tolist()==[True,True,False,False,True]
    assert np.array_equal(sampled({**src,'physical':src['physical'][::-1]},direct),link)
    restored=sampled(src,{**direct,'main':pack(~immediate&False)})
    assert np.array_equal(unroll(restored[1,0],5),a&b)
    assert np.array_equal(sampled(src,direct),link)
    nodes=dict(left=5,shore=7,right=8)
    by={edge['id']:dict(edge,km=3.) for edge in src['physical']}
    lines=dict(first=np.array([5,6,7]),last=np.array([8,7]))
    route=dict(fromEndpointId='left',toEndpointId='right',edgePathIds=['first','last'],
              nodePathIds=['left','shore','right'],km=6.)
    original=candidate_path(nodes,by,lines,route)
    assert original.tolist()==[5,6,7,8]
    bad=0
    for changed in [dict(route,km=4.),dict(route,nodePathIds=['left','right']),
                    dict(route,edgePathIds=['last','first']),dict(route,toEndpointId='left')]:
        bad+=reject(lambda:candidate_path(nodes,by,lines,changed))
    bad+=reject(lambda:candidate_path(dict(nodes,right=52),by,lines,route))
    # Clocks have non-power-of-two and non-byte-aligned lengths.
    mask=np.array([[1,1,0],[1,1,0],[1,0,1],[1,0,1]],bool)
    scope=SimpleNamespace(exists=lambda a,b,v:bool(v[0] and (v[1] or v[2])))
    clock=SimpleNamespace(columns=bitrows(mask))
    first,ids=longest_prefix(scope,clock,0,1,np.ones(4,bool))
    assert ids.tolist()==[0,1] and np.array_equal(first,mask[0])
    assert not scope.exists(0,1,intersection(clock.columns,np.ones(4,bool)))
    bad+=reject(lambda:intersection(clock.columns,np.zeros(4,bool)))
    for n in (1,7,8,9,129,2588,3000):
        bins=(np.arange(n)[:,None]+np.arange(5))%7>1
        assert np.array_equal(unroll(bitrows(bins),n),bins.T)
        for pulse in bins.T:
            out=windows(pulse)
            reconstructed=np.zeros(n,bool)
            for i,j in out['intervals']:
                reconstructed[i:j]=True
            assert np.array_equal(reconstructed,pulse)
    p=Planet()
    graph=SimpleNamespace(parent=np.arange(len(p.xyz)),xyz=p.xyz)
    wind=p.east.copy()
    path=np.array([8000,8001,8002])
    f=directional(p,graph,path,wind)
    g=directional(p,graph,path,-wind)
    assert f['forward']==g['opposing'] and f['lateral']==g['lateral']
    assert f['forward']!=g['forward']
    assert not any(directional(p,graph,path,0*wind).values())
    assert directional(p,graph,path,wind)==f
    bad+=reject(lambda:directional(p,graph,path[:1],wind))
    return dict(graph=controls,timingLengths=[1,7,8,9,129,2588,3000],route=original.tolist(),
                wind=f,reversed=g,invalid=bad,restore=True)


if __name__=='__main__':
    print(json.dumps(check(),allow_nan=False,indent=1))
