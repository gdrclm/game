"""One pressure lookup for a pair of dry-mass cuts on the same address."""
import ctypes
from functools import lru_cache
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
import numpy as np


@lru_cache(maxsize=1)
def kernel():
    with TemporaryDirectory() as work:
        so=Path(work)/'sections.so'
        subprocess.run(['c++','-std=c++17','-O3','-ffp-contract=off','-Wall','-Wextra','-Werror',
                        '-shared','-fPIC',Path(__file__).with_suffix('.cpp'),'-o',so],check=True)
        fn=ctypes.CDLL(str(so)).cuts
    real=np.ctypeslib.ndpointer(np.float64,flags=['C_CONTIGUOUS','ALIGNED'])
    index=np.ctypeslib.ndpointer(np.int64,flags=['C_CONTIGUOUS','ALIGNED'])
    fn.argtypes=[ctypes.c_int]*3+[real]*4+[index]+[real]*4
    fn.restype=ctypes.c_int
    return fn


class Pair:
    """Immutable geometry per local driver. Always sample the current thermal state."""
    def __init__(self,column,indices):
        p=column.dp
        if (p.ndim!=2 or p.dtype!=np.float64 or p.shape[0]<2 or p.size>=2**31
            or not np.isfinite(p).all() or not (p[0]==0).all() or (np.diff(p,axis=0)<0).any()
            or not np.array_equal(np.diff(p,axis=0),column.dm) or column.dm.dtype!=p.dtype
            or indices.ndim!=1 or indices.dtype.kind!='i' or len(indices)>=2**31
            or (indices<0).any() or (indices>=p.shape[1]).any()):
            raise ValueError('invalid column coordinates')
        self.p=p.copy(order='C')
        self.dm=column.dm.copy(order='C')
        self.link=indices.astype(np.int64,order='C',copy=True)
        for t in (self.p,self.dm,self.link):
            t.flags.writeable=False
        self.fn=kernel()

    def __call__(self,knots,left,right):
        q,prefix=knots
        if (self.p.ndim!=2 or self.p.shape[0]<2 or self.p.size>=2**31
            or self.dm.shape!=(self.p.shape[0]-1,self.p.shape[1])
            or self.link.ndim!=1 or len(self.link)>=2**31):
            raise ValueError('column geometry changed')
        if any(a.dtype!=np.float64 or a.shape!=shape for a,shape in (
            (q,self.p.shape),(prefix,self.p.shape),(left,self.link.shape),(right,self.link.shape))):
            raise ValueError('incompatible column observation')
        a,b=np.empty(self.link.shape),np.empty(self.link.shape)
        code=self.fn(*self.p.shape,len(a),self.p,self.dm,np.ascontiguousarray(q),np.ascontiguousarray(prefix),
                     self.link,np.ascontiguousarray(left),np.ascontiguousarray(right),a,b)
        if code:
            raise ValueError('invalid paired mass interval '+str(code))
        return a,b
