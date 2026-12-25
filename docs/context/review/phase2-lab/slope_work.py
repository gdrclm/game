"""Piecewise work of a lower parcel. Positive stratification is measured in each interval."""
from pathlib import Path
from functools import lru_cache
import ctypes
import subprocess
from tempfile import TemporaryDirectory
import numpy as np
from barrier_air import profile,invert
from slope_parcel import Ascent,evaluate


@lru_cache(maxsize=1)
def kernel():
    with TemporaryDirectory() as work:
        so=Path(work)/'slope.so'
        subprocess.run(['c++','-std=c++17','-O3','-ffp-contract=off','-Wall','-Wextra','-Werror',
                        '-shared','-fPIC',Path(__file__).with_suffix('.cpp'),'-o',so],check=True)
        fn=ctypes.CDLL(str(so)).accessible
    real=np.ctypeslib.ndpointer(np.float64,flags='C_CONTIGUOUS')
    fn.argtypes=[ctypes.c_int]*2+[real]*7
    fn.restype=ctypes.c_int
    return fn


def exact(depth,dry,wet,energy,lcl):
    n=len(energy)
    if not (dry.ndim==2 and energy.shape==(n,) and lcl.shape==energy.shape
            and n==len(dry) and wet.shape==dry.shape and depth.shape==(n,dry.shape[1]+1)
            and max(depth.shape)<2**31 and (lcl>=0.).all() and np.isfinite(lcl).all()):
        raise ValueError('incompatible energy profile')
    h=np.empty_like(energy)
    again=np.empty_like(energy)
    code=kernel()(n,dry.shape[1],depth,dry,wet,energy,lcl,h,again)
    if code:
        raise ValueError('column work '+str(code))
    return h,again


def integral(z,n2,x):
    return np.sum(n2*np.maximum(np.minimum(z[:,1:],x[:,None])**2-z[:,:-1]**2,0.),axis=1)


class Stratified(Ascent):
    def layers(self,phase,r):
        z,dry,wet=profile(self.thermal,phase,self.idx,self.crest,self.base,r)
        critical=invert(dry,z,self.speed)[0]
        if (not np.isfinite(dry+wet).all() or not (np.all(dry>=0) and np.all(wet>=0))
                or not np.array_equal(self.depth,z[-1])):
            raise ValueError('invalid stratification')
        lat=np.where(self.thermal.north,phase,1.-phase)
        temp=np.stack([self.thermal.level(k,lat)[1].ravel()
                       for k in range(2+int(self.crest.max()))])
        t=evaluate(temp,self.idx,self.base)
        drop=self.dry_adiabat(t,critical)
        if (drop[critical>1.e-7]>=0.).any():
            raise ValueError('invalid dry saturation path')
        factor=np.divide(critical,-drop,out=np.zeros_like(critical),where=drop<0)
        return z.T.copy(),np.column_stack([dry.T,wet.T,factor]),t,critical

    def precompute(self,r,segments):
        if type(r)!=int or r<1 or type(segments)!=int or segments<1:
            raise ValueError('bad resolution')
        self.segments=segments
        self.resolution=r
        self.z,first,_,_=self.layers(0.,r)
        self.cache=np.empty((segments+1,*first.shape))
        self.cache[0]=first
        for j in range(1,segments+1):
            z,a,_,_=self.layers(j/segments,r)
            assert np.array_equal(z,self.z)
            self.cache[j]=a
        self.reentry=0
        self.faceSteps=0

    def apply(self,pars,rh,*,exact_lcl=None):
        if not (rh.shape==self.depth.shape and np.isfinite(rh).all() and
                (rh>=0).all() and (rh<=1.+1.e-12).all() and pars.shape==self.cache[0].shape):
            raise ValueError('humidity or source levels')
        n=self.z.shape[1]-1
        lcl=exact_lcl
        if lcl is None:
            lcl=np.minimum(self.depth,-np.log(np.clip(rh,np.finfo(float).tiny,1.))*pars[:,-1])
        dry,wet=pars[:,:n].copy(),pars[:,n:-1].copy()
        h,again=exact(self.z,dry,wet,self.energy,lcl)
        self.reentry+=int(again.sum())
        self.faceSteps+=len(h)
        return self.layer(h),h,np.minimum(lcl,h)
