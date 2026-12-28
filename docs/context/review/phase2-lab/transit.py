"""Separately selectable moist tracer transport for the laboratory sphere."""
import numpy as np
from simulation import inputs,SHAPE,Planet
from sphere import N
from pin import digest,DAY
from vertical import LOW
from calendar5 import Schedule,weights
from exchange4 import profiles
from slope_work import Stratified
from layer_flow import LayerFlow
from sill_air import projected,columnAbove

VERSION='lab-layer-crossing-1'


def forcing(p,source,stats):
    lon=np.arctan2(p.xyz[:,1],p.xyz[:,0])
    x=np.rint(255*(.5+lon/(2*np.pi))).astype(int)
    y=np.rint(127*(.5-p.lat/np.pi)).astype(int)
    ids=x+256*y
    u,v,s=[np.asarray(source[k+'Values'])[ids] for k in ('x','y','magnitude')]
    wind=(p.east*u[:,None]+p.south*v[:,None])*(5*s/np.hypot(u,v))[:,None]
    if digest(ids)!=stats['addresses'] or digest(wind)!=stats['wind']:
        raise ValueError('wind identity')
    return wind


def build(p,driver,wind,parcel=Stratified):
    mass=driver.pivotMass.ravel()/LOW
    terrain=driver.thermal.z.ravel()
    shared=np.maximum(terrain[p.i],terrain[p.j])
    above=[columnAbove(driver.thermal,0.,idx,shared)[0] for idx in (p.i,p.j)]
    common=.5*(above[0]+above[1])
    flux,err=projected(p,common,wind)
    flow=getattr(driver,'flow_type',MoistFlow)(p,mass,flux,terrain,above)
    up=flow.up
    if len(up):
        speed=abs(flux[up])/common[up]/p.length[up]
        flow.lift=parcel(driver.thermal,flow.src,shared[up],speed,mass)
    else:
        flow.lift=None
    return flow,err,flux


class MoistFlow(LayerFlow):
    def bind(self,clock,driver):
        if driver.flow is not self or driver.n*4!=driver.calendar.size:
            raise ValueError('detached clock')
        self.clock=clock
        self.phases=driver.calendar.ravel()
        self.tick=clock.number
        self.proof=np.zeros((12,5))
        self.peak=np.zeros(12)
        self.n=driver.n

    def transfer(self,x,y,lo,hi,share,h,phase,dt):
        return self.remap(x,y,share,dt)

    def advect_layers(self,x,y,lo,hi,dt):
        if (self.lift is not None and not isinstance(self.lift,Stratified)) or self.clock.number!=self.tick or self.tick>=12*self.n:
            raise ValueError('asynchronous weather')
        key=self.tick//self.n
        self.tick+=1
        if self.lift is None:
            return self.advance(x,dt)[0],self.advance(y,dt)[0]
        phase=self.phases[self.clock.number%len(self.phases)]
        pars=self.lift.interpolated(phase)
        rh=x.ravel()[self.src]/lo.ravel()[self.src]
        share,h,sat=self.lift.apply(pars,rh)
        a,b=self.transfer(x,y,lo,hi,share,h,phase,dt)
        error=(a.sum()+b.sum())-(x.sum()+y.sum())
        if not (a.min()>=0 and b.min()>=0 and abs(error)<1.e-7 and np.isfinite(a+b).all()):
            raise ArithmeticError('tracer balance')
        self.peak[key]=max(self.peak[key],abs(error)/N)
        self.proof[key]+=np.array([self.f.sum(),np.sum(self.f*share),np.sum(self.f*(h>sat)),
                                    np.sum(self.f*h),np.sum(self.f*(h>=self.lift.depth))])
        return a,b


class Transit(Schedule):
    def __init__(self,p,z,wind,*,r=2,segments=8,refinement=1,parcel=Stratified):
        # Reuse the thermal schedule and compact column lookup, without running a climate step.
        super().__init__(p,z,wind,'cosine',1)
        if type(refinement)!=int or refinement not in (1,2,4):
            raise ValueError('refinement')
        self.flow,div,flux=build(p,self,forcing(p,wind,self.stats),parcel)
        self.n=n=int(np.ceil(90*DAY/min(self.flow.limit,DAY/4)))*refinement
        self.dt=dt=90*DAY/n
        self.calendar=weights(n,self.method)
        cols=[k[0] for k in self.pivots]
        b=[k[1] for k in self.pivots]
        mass,parts=profiles(p,z,cols,n,(1,2,3,4))
        assert np.array_equal(mass,self.pivotMass)
        self.pivots=[(c,l,t,mass) for c,l,t in zip(cols,b,parts,strict=True)]
        self.triggerWeights=[v[0] for v in parts[0]]
        self.identity=digest(self.calendar,mass,self.reference.p,self.reference.speed,self.thermal.z,
                             *[q[0].t for q in self.pivots])
        lift=self.flow.lift
        if lift is not None:
            lift.precompute(r,segments)
        self.stats={k:self.stats[k] for k in ('addresses','wind','A','T')}
        self.stats.update(flux=digest(flux),carrier=self.flow.key,massResidual=div,
                          ascents=len(self.flow.up),maxCFL=float(dt*self.flow.rate.max()),
                          resolution=r,segments=segments,refinement=refinement,
                          stability=digest(lift.cache) if lift is not None else None)

    def summary(self):
        return {**super().summary(),'version':VERSION,'flow':self.flow.key}
