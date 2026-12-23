"""A change in prescribed temperature only. Exact step means, fixed dry column and flow."""
import math
import copy
from lab5 import VERSION
import numpy as np
from phaseclock import Thermal
from thermo import CE,DAY,ZERO,Column,specific
from pin import SHAPE,digest
from exchange4 import profiles
from weather import atmosphere

METHODS=('cosine','linear','legacy')
WEIGHTS=(0.,.5,1.,.5)


def weights(n,method):
    if type(n) is not int or n<=0 or method not in METHODS:
        raise ValueError('calendar')
    t=(np.arange(n)+.5)/n
    if method=='cosine':
        # Mean over [j/n,(j+1)/n]. The second quadrant reuses the first backwards.
        u=.5*(1.-np.cos(math.pi*t)*np.sinc(.5/n))
    elif method=='linear':
        u=t
    else:
        u=np.full(n,.5)
    u[n-n//2:]=1-u[:n//2][::-1]
    if n%2:
        u[n//2]=.5
    if not ((u>0).all() and (u<1).all() and (np.diff(u)>=0).all() and abs(u.mean()-.5)<5e-16):
        raise ValueError('season support')
    return np.stack([np.zeros(n),u,np.ones(n),u[::-1]])


def smooth(t):
    if not math.isfinite(t):
        raise ValueError('nonfinite phase')
    t=t%4
    if t<1:
        return 0.
    if t<2:
        return .5*(1-math.cos(math.pi*(t-1)))
    if t<3:
        return 1.
    return .5*(1+math.cos(math.pi*(t-3)))


class Schedule:
    """Compress only *equal* columns. Keep actual speed per centre, even for equal heights."""
    def __init__(self,p,z,wind,method,refinement):
        if type(refinement) is not int or refinement not in (1,2,4):
            raise ValueError('refinement')
        flow,cols,b,stats,coarse=atmosphere(p,z,wind)
        self.n=n=coarse*refinement
        self.method=method
        self.flow=flow
        self.dt=dt=90*DAY/n
        self.calendar=weights(n,method)
        self.stats=dict(stats,maxCFL=float(dt*flow.rate.max()))
        if dt>flow.limit or self.stats['maxCFL']>1:
            raise ValueError('CFL')
        self.pivotMass,parts=profiles(p,z,cols,n,(1,2,3,4))
        self.pivots=[(c,l,f,self.pivotMass) for c,l,f in zip(cols,b,parts,strict=True)]
        self.triggerWeights=[v[0] for v in parts[0]]
        self.thermal=base=Thermal(p,z,cols[0].speed)
        self.reference=cols[0]
        self.cache={}
        # Column.temperature, saturation integral and parcel thresholds have no wind factor.
        # Wind-dependent exchange and timing are recomputed after expansion.
        keys=('m','h','north','z')
        raw=np.column_stack([getattr(base,k).ravel() for k in keys])
        _,idx,self.lookup=np.unique(raw,axis=0,return_index=True,return_inverse=True)
        self.lookup=self.lookup.reshape(SHAPE)
        self.compact=copy.copy(base)
        for k in keys:
            setattr(self.compact,k,getattr(base,k).ravel()[idx,None])
        self.compact.speed=np.zeros((len(idx),1))
        self.identity=digest(self.calendar,self.pivotMass,self.reference.p,self.reference.speed,base.z,
                             *[q[0].t for q in self.pivots])

    def pack(self,weight):
        c,b,parts,mass=self.compact.column(weight,self.dt)
        # One scalar for each column and phase. No interpolation of q_sat or condensation.
        return np.stack([c.t[:,0],c.capacity[:,0],b[:,0],*[part[1][:,0] for part in parts]])

    def unpack(self,packed):
        c=Column.__new__(Column)
        c.p,c.speed=self.reference.p,self.reference.speed
        c.t,c.capacity,lower,*cut=packed[:,self.lookup]
        c.exchange=c.p/(287.05*c.t)*CE*c.speed
        c.potential=c.exchange*specific(c.t,c.p)
        mass=self.pivotMass
        fraction=-np.expm1(-self.dt*np.where(c.t>=ZERO,c.exchange/mass,0.))
        return c,lower,[(w,u,fraction) for w,u in zip(self.triggerWeights,cut,strict=True)],mass

    def step(self,season,j):
        if type(season) is not int or type(j) is not int or not (0<=season<4 and 0<=j<self.n):
            raise ValueError('outside schedule')
        w=self.calendar[season,j]
        if self.method=='legacy' or season%2==0:
            return self.pivots[season]
        key=j if season==1 else self.n-j-1
        if key not in self.cache:
            self.cache[key]=self.pack(w)
        return self.unpack(self.cache[key])

    def summary(self):
        return dict(version=VERSION,method=self.method,steps=self.n,seconds=self.dt,
                    windAddresses=self.stats['addresses'],clock=self.identity,
                    seasonalMean=self.calendar.mean(axis=1).tolist(),
                    peakChange=float(np.abs(np.diff(self.calendar.ravel(),append=0.)).max()),
                    columns=self.compact.speed.size)


def discrepancy(left,right):
    a,b,p,m=left
    c,d,q,n=right
    out={}
    for key,v,w in [(k,getattr(a,k),getattr(c,k)) for k in ('t','p','speed','capacity','exchange','potential')]+[
                    ('lower',b,d),('parts',np.asarray(p),np.asarray(q)),('mass',m,n)]:
        assert np.allclose(v,w,rtol=1.e-12,atol=1.e-11),key
        out[key]=float(np.max(np.abs(v-w)))
    return out
