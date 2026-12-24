"""Distance is a physical length (km). No viability or consumption model."""
import ctypes
from functools import lru_cache
from pathlib import Path
from tempfile import TemporaryDirectory
import subprocess
import numpy as np
from lab5 import HOME
from sphere import arc,N


@lru_cache(maxsize=1)
def kernel():
    with TemporaryDirectory() as where:
        file=Path(where)/'walk.so'
        subprocess.run(['c++','-std=c++17','-Wall','-Wextra','-Werror','-fPIC','-O3',
                        '-shared',HOME/'walk5.cpp','-o',file],check=True)
        op=ctypes.CDLL(str(file)).distances
    def ptr(dtype):
        return np.ctypeslib.ndpointer(dtype,flags=('C_CONTIGUOUS','ALIGNED'))
    op.argtypes=[ctypes.c_int,ctypes.c_int,ptr(np.int32),ptr(np.float64),*[ptr(np.bool_)]*3,
                 np.ctypeslib.ndpointer(np.float64,flags=('C_CONTIGUOUS','ALIGNED','WRITEABLE'))]
    op.restype=ctypes.c_int
    return op


class Walk:
    def __init__(self,p):
        n=p.neighbors
        if n.shape!=(N,4) or n.min()<0 or n.max()>=N or n.dtype.kind not in 'iu':
            raise ValueError('incompatible mesh')
        self.dst=np.ascontiguousarray(n,dtype=np.int32)
        self.length=np.ascontiguousarray(arc(p.xyz[:,None],p.xyz[n])/1000,dtype=np.float64)
        if self.length.shape!=self.dst.shape or not np.isfinite(self.length).all() or self.length.min()<=0:
            raise ValueError('physical distance')
        self.op=kernel()

    def distance(self,dry,stream,lake):
        if not all(v.dtype==bool and v.shape==(N,) for v in (dry,stream,lake)):
            raise ValueError('water coverage')
        out=np.empty(N)
        code=self.op(N,4,self.dst,self.length,*map(np.ascontiguousarray,(dry,stream,lake)),out)
        if code:
            raise ValueError('invalid physical access '+str(code))
        return out
