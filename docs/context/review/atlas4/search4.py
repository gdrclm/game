"""Independent connectivity and shortest-path checks without map-edge assumptions."""
import ctypes as ct
from functools import lru_cache
import subprocess
from tempfile import TemporaryDirectory
from pathlib import Path
import numpy as np
from scipy.sparse.csgraph import dijkstra
from settings import HERE
from sphere import R,N,arc


@lru_cache(None)
def kernel():
    with TemporaryDirectory() as d:
        path=Path(d)/'transport.so'
        subprocess.run(['c++','-std=c++17','-Wall','-Wextra','-Werror','-O3','-fPIC','-shared',
                        str(HERE/'search4.cpp'),'-o',str(path)],check=True)
        lib=ct.CDLL(str(path))
    ptr=lambda code:np.ctypeslib.ndpointer(np.dtype(code),flags=('C_CONTIGUOUS','ALIGNED'))
    i,flag,real=map(ptr,('i4','u1','f8'))
    lib.severed.argtypes=[ct.c_int,i,flag,ct.c_int,i,i,i]
    lib.traverse.argtypes=[ct.c_int,i,i,real,real,ct.c_double,i,flag,ct.c_int,ct.c_int,i,real,i]
    return lib


def severed(neighbors,wet,tests):
    if not tests:
        return np.zeros(0,dtype=bool)
    adj=np.ascontiguousarray(neighbors,np.int32)
    starts=np.array([0]+[len(q) for q in tests]).cumsum(dtype=np.int32)
    rows=np.asarray([u for q in tests for u in q],np.int32)
    result=np.empty(len(tests),np.int32)
    if (adj.shape!=(len(wet),4) or np.any((adj<0)|(adj>=len(wet))) or
            wet.ndim!=1 or starts[-1]!=len(rows)):
        raise ValueError('bad cut support')
    err=kernel().severed(len(wet),adj,np.ascontiguousarray(wet,np.uint8),len(tests),starts,rows,result)
    if err:
        raise ValueError('cut requires a simple connected water path',err)
    return result.astype(bool)


def check_length(s,g,path,km,closed):
    if len(path)==0 or len(np.unique(path))!=len(path) or np.any(closed[s.parent[path]]):
        raise ValueError('closure or loop')
    if len(path)<2:
        if km!=0:
            raise ValueError('nonzero movement')
        return
    edges=g[path[:-1],path[1:]].A1
    physical=arc(s.xyz[path[:-1]],s.xyz[path[1:]])/1000
    if (np.any(edges<=0) or not np.allclose(physical,edges,rtol=1e-14,atol=1e-11) or
            not np.isclose(physical.sum(),km,rtol=1e-12,atol=1e-10)):
        raise ValueError('unmeasured line')


class Navigator:
    def __init__(self,s,g):
        self.s,self.g=s,g
        size=len(s.parent)
        if (g.shape!=(size,size) or g.nnz!=g.indptr[-1] or g.indices.size!=g.nnz or
                np.any(g.indices<0) or np.any(g.indices>=size) or not g.has_canonical_format or
                s.xyz.shape!=(size,3) or s.parent.shape!=(size,) or np.any((s.parent<0)|(s.parent>=N))):
            raise ValueError('bad graph')
        self.answer=np.empty(size,np.int32)
        self.visited=0
        self.calls=0

    def go(self,src,dst,blocked=(),control=False):
        g,s=self.g,self.s
        mask=np.zeros(N,np.uint8)
        mask[list(blocked)]=1
        visited=np.zeros(1,np.int32)
        km=np.zeros(1)
        n=kernel().traverse(len(s.parent),g.indptr,g.indices,g.data,s.xyz,R/1000,s.parent,mask,
                            int(src),int(dst),self.answer,km,visited)
        if n<0:
            raise ValueError('missing or closed terminal')
        self.calls+=1
        self.visited+=int(visited[0])
        if control:
            # Remove incoming and outgoing edges, preserving original weights.
            cut=g.copy()
            cut.data[mask[s.parent[g.indices]]>0]=0
            cut.data[np.repeat(mask[s.parent]>0,np.diff(g.indptr))]=0
            cut.eliminate_zeros()
            ref=dijkstra(cut,indices=int(src))[dst]
            assert bool(n)==bool(np.isfinite(ref)) and (not n or np.isclose(km[0],ref,rtol=1e-12))
        if not n:
            return None,np.empty(0,np.int32)
        path=self.answer[n-1::-1].copy()
        assert path[0]==src and path[-1]==dst
        check_length(s,g,path,km[0],mask)
        return float(km[0]),path
