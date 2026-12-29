"""Coincident physical reachability for every coastal land support before strategic selection."""
from pathlib import Path
from functools import lru_cache
from tempfile import TemporaryDirectory
import subprocess
import ctypes as ct
import numpy as np
from scipy.sparse import csr_matrix
from scipy.sparse.csgraph import connected_components
import json
import sys
from links5 import reference,verify_indices
from route_state import content,unpack,Planet,E,read,load,PRIMARY
from simulation import save

VERSION='lab-all-shores-1'


@lru_cache(maxsize=1)
def kernel():
    with TemporaryDirectory() as tmp:
        lib=Path(tmp)/'reach.so'
        subprocess.run(['c++','-std=c++17','-Wall','-Wextra','-Werror','-fPIC','-O3','-shared',
                       str(Path(__file__).with_suffix('.cpp')),'-o',str(lib)],check=True)
        call=ct.CDLL(str(lib)).axis_reach
    i,b=[np.ctypeslib.ndpointer(np.dtype(k),flags=('C_CONTIGUOUS','ALIGNED')) for k in ('i4','u1')]
    call.argtypes=4*[ct.c_int]+[i,i,i,b,b,b]
    call.restype=ct.c_int
    return call


def reach(i,j,wet,hubs,active):
    n=len(wet)
    if (wet.ndim!=1 or wet.dtype!=bool or n>=2**31 or active.ndim!=2 or active.shape[1]!=n
            or active.dtype!=bool or not 0<len(active)<2**31 or not 0<len(i)==len(j)<2**31
            or len(hubs)>n or len(np.unique(hubs))!=len(hubs)):
        raise ValueError('graph size')
    a,b,h=[verify_indices(k,n) for k in (i,j,hubs)]
    out=np.empty((len(active),len(h),len(h)),np.uint8)
    if kernel()(n,len(i),len(active),len(h),a,b,h,np.ascontiguousarray(wet,np.uint8),
                  np.ascontiguousarray(active,np.uint8),out):
        raise ValueError('bad support')
    if not np.array_equal(out,out.transpose(0,2,1)) or np.any(((out&6)>0)&((out&1)==0)):
        raise ValueError('inconsistent transfer')
    return out


def check(i,j,wet,ids,active):
    raw=reference(i,j,~wet,ids,active)
    dry=~wet&active
    mask=dry[i]&dry[j]
    graph=csr_matrix((np.ones(mask.sum(),bool),(i[mask],j[mask])),shape=(len(dry),len(dry)))
    _,partition=connected_components(graph,directed=False)
    ground=(partition[ids,None]==partition[None,ids])&active[ids,None]&active[None,ids]
    return raw+(ground.astype(np.uint8)<<2)


def frontier(active):
    # Leave constant columns out of the subset comparison. A strict superset
    # always contains more available cells. Equal sets retain the first instant.
    if active.dtype!=bool or active.ndim!=2 or not len(active):
        raise ValueError('clock')
    varying=np.any(active!=active[:1],axis=0)
    a=np.packbits(active[:,varying],axis=1)
    table,first,inv=np.unique(a,axis=0,return_index=True,return_inverse=True)
    order=np.lexsort((first,-active[first].sum(1)))
    witness=np.full(len(table),-1)
    while order.size:
        idx=order[0]
        contained=~np.any(table[order]&~table[idx],axis=1)
        assert contained[0]
        witness[order[contained]]=first[idx]
        order=order[~contained]
    assert (witness>=0).all()
    parent=witness[inv.ravel()]
    assert not np.any(a&~a[parent])
    return parent,len(table)


def distribution(v,x,y):
    value=v[:,x,y]
    def summary(mask):
        steps=mask.sum(0)
        return dict(ever=int((steps>0).sum()),always=int((steps==len(mask)).sum()),
                    never=int((steps==0).sum()),ticks=int(steps.sum()))
    return dict(pairs=len(x),mixed=summary((value&1)>0),marine=summary((value&2)>0),
                dry=summary((value&4)>0),transferOnly=summary(value==1))


def survey(state,test):
    p,t=state.p,state.t
    wet=t.liquid
    active=state.calendar
    hubs=state.ids
    v=reach(p.i,p.j,wet,hubs,active)
    parent,k=frontier(active)
    points=np.unique(parent)
    assert not np.any(v&~v[parent])
    a,b=t.parent[t.bank],t.parent[t.water]
    assert np.array_equal((state.coast['signals'][state.coast['link']]&1)!=0,
                           (active[:,a]&active[:,b]).T)
    j,l=np.triu_indices(len(hubs),1)
    separate=state.bodies[j]!=state.bodies[l]
    known=np.array([q['anchorCell'] for q in state.kin['continents']])
    large=np.isin(state.bodies,known)
    continental=large[j]&large[l]&separate
    checks=np.unique(np.r_[0,active.sum(1).argmin(),np.arange(1,5)*state.n-1,points])
    for n in checks:
        assert np.array_equal(v[n],check(p.i,p.j,wet,hubs,active[n]))
    # Full-resolution verification is independent of the contraction and uses actual roots.
    for n in (0,len(active)-1,active.sum(1).argmin()):
        raw=check(t.i,t.j,t.z<=0,state.deep,active[n,t.parent])
        assert np.array_equal(v[n],raw)
    if test:
        reverse=reach(p.j[::-1],p.i[::-1],wet,hubs[::-1],active[::-1])
        assert np.array_equal(v,reverse[::-1,::-1,::-1])
    # Pack only the upper triangle. Store roots explicitly so the registry is recoverable.
    raw=v[:,j,l].T
    product=dict(order=state.hubs,rootTokens=t.tokens[state.deep],body=state.bodies,
        maximal=points,witness=parent,mixed=np.packbits(raw&1,axis=1,bitorder='little'),
        marine=np.packbits((raw>>1)&1,axis=1,bitorder='little'),land=np.packbits((raw>>2)&1,axis=1,bitorder='little'))
    for i,k0 in enumerate(('mixed','marine','land')):
        assert np.array_equal(np.unpackbits(product[k0],axis=1,count=len(v),bitorder='little'),(raw>>i)&1)
    path=state.base/f'{state.s}-reach.npz'
    save(str(path),**product)
    key=content(product)
    assert key==content(unpack(path))
    counts=dict(total=len(hubs),bodies=len(np.unique(state.bodies)),mainlandBodies=len(known),
        landfall=len(a),everLanding=int(((state.coast['signals']&1)>0).any(1)[state.coast['link']].sum()),
        simultaneous=int(np.sum((state.coast['signals']&1)>0)),permanentLake=int((~wet&~active.any(0)).sum()),
        transientDry=int((~t.clear&~wet&active.any(0)).sum()),maximal=len(points),masks=k,steps=len(active),
        macroTests=len(checks),fineTests=3,replay=test)
    print(state.s,counts,file=sys.stderr,flush=True)
    return dict(**state.meta,version=VERSION,proof=key,summary=counts,
        allPairs=distribution(v,j,l),between=distribution(v,j[separate],l[separate]),
        continent=distribution(v,j[continental],l[continental]))


if __name__=='__main__':
    out=Path(sys.argv[1])
    p=Planet()
    ids=list(map(int,sys.argv[2:])) or PRIMARY
    print(json.dumps([survey(load(out,p,i),i in (5,6)) for i in ids],allow_nan=False,indent=1))
