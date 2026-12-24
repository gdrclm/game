"""Connected water and dry corridors on common time support."""
from pathlib import Path
from functools import lru_cache
import ctypes
import subprocess
from tempfile import TemporaryDirectory
import numpy as np
from scipy.sparse import csr_matrix
from scipy.sparse.csgraph import connected_components
from lab5 import HOME


@lru_cache(maxsize=1)
def kernel():
    with TemporaryDirectory() as where:
        file=Path(where)/'links.so'
        subprocess.run(['c++','-std=c++17','-Wall','-Wextra','-Werror','-fPIC','-O3',
                        '-shared',HOME/'links5.cpp','-o',file],check=True)
        op=ctypes.CDLL(str(file)).links
    def ptr(dtype):
        return np.ctypeslib.ndpointer(dtype,flags=('C_CONTIGUOUS','ALIGNED'))
    op.argtypes=[*[ctypes.c_int]*4,*[ptr(np.int32)]*3,*[ptr(np.bool_)]*2,
                 np.ctypeslib.ndpointer(np.uint8,flags=('C_CONTIGUOUS','ALIGNED','WRITEABLE'))]
    op.restype=ctypes.c_int
    return op


def verify_indices(a,n):
    if a.ndim!=1 or not a.size or a.dtype.kind not in 'iu' or a.min()<0 or a.max()>=n:
        raise ValueError('invalid edge or hub')
    return np.ascontiguousarray(a,dtype=np.int32)


def physical(i,j,land,hubs,active):
    n=len(land)
    if (land.ndim!=1 or land.dtype!=bool or n>=2**31 or active.ndim!=2 or active.dtype!=bool or
            active.shape[1]!=n or len(i)!=len(j) or not 1<=len(hubs)<=32 or not 0<len(active)<2**31):
        raise ValueError('physical graph shape')
    a,b,end=[verify_indices(x,n) for x in (i,j,hubs)]
    out=np.empty((len(active),len(hubs),len(hubs)),dtype=np.uint8)
    code=kernel()(n,len(i),len(active),len(hubs),a,b,end,
                  np.ascontiguousarray(land),np.ascontiguousarray(active),out)
    if code or not np.array_equal(out,out.transpose(0,2,1)) or (out==2).any():
        raise ValueError('invalid components')
    return out


def reference(i,j,land,hubs,active):
    def groups(mask):
        rows,cols=i[mask],j[mask]
        graph=csr_matrix((np.ones(len(rows)),(rows,cols)),shape=(len(land),)*2)
        return connected_components(graph,directed=False,return_labels=True)[1]
    viable=active[i]&active[j]
    same=land[i]==land[j]
    complete=groups(viable)
    partition=groups(viable&same)
    select=viable&~same
    a,b=i[select],j[select]
    coast=np.where(land[a],a,b)
    water=np.where(land[a],b,a)
    accessible=[]
    for h in hubs:
        eligible=partition[coast]==partition[h]
        accessible.append(set(partition[water[eligible]]) if active[h] else set())
    result=active[hubs,None]&active[None,hubs]&(complete[hubs,None]==complete[None,hubs])
    direct=np.array([[bool(a&b) for b in accessible] for a in accessible])
    return result.astype(np.uint8)+2*direct.astype(np.uint8)


def windows(mask):
    if mask.ndim!=1 or mask.dtype!=bool or not mask.size:
        raise ValueError('incomplete path window')
    edges=np.flatnonzero(np.diff(np.r_[False,mask,False].astype(np.int8)))
    widths=edges[1::2]-edges[::2]
    assert widths.sum()==mask.sum()
    return dict(count=int(mask.sum()),continuous=int(widths.max(initial=0)),
                crossingStart=bool(mask[0]),crossingEnd=bool(mask[-1]),intervals=edges.reshape(-1,2).tolist())


def tests():
    # Land - water - transit island - water - land. No large-island proxy.
    land=np.array([1,0,1,0,1,0,0],bool)
    i=np.array([0,1,2,3,1,5,6])
    j=np.array([1,2,3,4,5,6,3])
    ends=np.array([0,4])
    active=np.ones((5,len(land)),bool)
    active[0,5]=False
    active[1,6]=False
    active[2,[2,6]]=False
    active[3,4]=False
    source=physical(i,j,land,ends,active)
    assert source[:,0,1].tolist()==[1,1,0,0,3]
    assert np.array_equal(source,np.stack([reference(i,j,land,ends,t) for t in active]))
    assert np.array_equal(source,physical(j[::-1],i[::-1],land,ends,active))
    assert np.array_equal(source,physical(i,j,land,ends,active[::-1])[::-1])
    direct=active[:,[0,1,5,6,3,4]].all(1)
    assert direct[:2].sum()==0 and active[:2].any(0).all() and direct.sum()==1
    assert windows(direct)['intervals']==[[4,5]]
    assert windows(active[:,0])['continuous']==len(active)
    assert not windows(~active[:,0])['count']
    bad=0
    for args in [(i+8,j,land,ends,active),(i,i,land,ends,active),(i,j,land,np.array([0,1]),active),
                 (i,j,land,ends,active[:,:-1]),(i,j,land,ends,active.astype(float)),(i,j[:-1],land,ends,active)]:
        try:
            physical(*args)
        except ValueError:
            bad+=1
    assert bad==6
    return dict(transit=source[:,0,1].tolist(),independent=len(active),rejected=bad,
                timing=windows(direct),oppositeDirection=True)


if __name__=='__main__':
    import json
    print(json.dumps(tests(),allow_nan=False,indent=1))
