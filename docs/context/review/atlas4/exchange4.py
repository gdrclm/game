"""Limited moist convection, kinetic observations and energy-limited snow exchange."""
from dataclasses import dataclass

import numpy as np

from settings import VERSION
from pin import KM,DAY,SHAPE,columns,digest
from vertical import LOW,Exchange,G,ZERO,specific
from convective import onset,CP,LV

FUSION = 334000.
LS = LV + FUSION
HEAVY = 7.62
GALE = 17.2
STORM = 24.5


def profile(h,thermal,cols,dt,depths=(1,2,3,4)):
    levels = np.asarray(depths,float)
    if not (dt>0 and np.isfinite(dt) and np.all(np.diff(levels)>0)
            and len(levels) and levels[0]>0 and levels[-1]+h.max()<20):
        raise ValueError('convective support')
    a,_ = columns(h,thermal,cols[0].speed)
    top = [columns(h+k,thermal,cols[0].speed)[1] for k in levels]
    wind_mass = a*LOW
    forcings = []
    for season,c in enumerate(cols):
        dp=c.p-top[-1][season].p
        prev=c.p
        weights=0.
        parts=[]
        for k,r in zip(levels,top,strict=True):
            layer=r[season]
            weight=(prev-layer.p)/dp
            assert np.all(weight>0)
            trigger,portion=onset(c,layer,wind_mass,k*1000,dt)
            parts.append((weight,trigger,portion))
            weights+=weight
            prev=layer.p
        assert np.allclose(weights,1.,atol=2e-14,rtol=0.)
        forcings.append(parts)
    return wind_mass,forcings


def profiles(p,z,cols,n,depths):
    thermal=(1-(abs(p.lat)/(np.pi/2))**1.18).reshape(SHAPE)
    assert np.array_equal(p.lat>=0,(np.arange(p.lat.size)//256<=63))
    return profile(np.maximum(z,0)*KM,thermal,cols,90*DAY/n,depths)


class Overturn(Exchange):
    """Split the initial lower parcel among tested levels, never re-spend its vapor."""
    def __init__(self,c,b,dt,parts,g):
        super().__init__(c.capacity,b,dt,1000.)
        self.forcing=parts
        self.g=g
        self.amount,self.count,self.duration,self.energy=[np.zeros_like(c.t) for _ in range(4)]
        if not hasattr(g,'active'):
            g.active=np.zeros_like(c.t,dtype=bool)
        if parts and not np.allclose(sum(w for w,_,_ in parts),1.,atol=2e-14,rtol=0):
            raise ValueError('air column weights')
        if any(np.any((w<0)|(trigger<0)|(f<0)|(f>1)) or not np.isfinite(w+trigger+f).all() for w,trigger,f in parts):
            raise ValueError('parcel energy')

    def advance(self,flow,x,y,supply):
        lo,hi,taken,j=super().advance(flow,x,y,supply)
        moved=np.zeros_like(lo)
        surplus=np.zeros_like(lo)
        for w,cut,share in self.forcing:
            eligible=w*np.maximum(lo-cut,0)
            surplus+=eligible
            moved+=eligible*share
        assert np.all(moved<=surplus) and np.all(surplus<=lo+1e-12)
        active=moved>0
        self.count+=active & ~self.g.active
        self.duration+=active
        self.g.active=active
        self.amount+=moved
        self.energy+=LV*surplus
        return lo-moved,hi,taken,j+moved


class Snow:
    """Conditional heat budget (J/m²). No photon source, glacier sink or humidity floor."""
    def __init__(self,c,mass,dt):
        boundary=np.minimum(c.t,ZERO)
        self.atIce=specific(boundary,c.p)
        # One-sided upper slope on the cold (ice) side of Murphy & Koop.
        # d ln(e_i)/dT, e_i from the archived saturation law.
        slope=(5723.265/boundary**2+3.53068/boundary-.00728332)
        dq=slope*self.atIce*(1+.378/.622*self.atIce)
        self.correction=1+LS/CP*dq
        self.mass=mass
        self.ventilation=c.exchange*dt
        self.warm=CP*np.maximum(0,c.t-ZERO)/LS
        self.heat=self.ventilation*LS*self.warm
        self.boundary=boundary

    def request(self,lo,stored):
        deficit=np.maximum(0,self.atIce-lo/self.mass)
        warm=np.minimum(self.warm,deficit)
        # A tangent is a lower bound for saturation at a colder interface.
        dry=(deficit-warm)/self.correction
        sub=np.minimum(stored,self.ventilation*(warm+dry))
        return sub,self.heat+LS*self.ventilation*dry, self.boundary-dry*LS/CP


def eventMasks(rainRate,speed):
    if (rainRate.shape!=speed.shape or not np.all(np.isfinite(rainRate+speed))
            or rainRate.min()<0 or speed.min()<0):
        raise ValueError('missing or invalid weather')
    return rainRate>=HEAVY,speed>=GALE,speed>=STORM


class Clock:
    def __init__(self,shape):
        self.open=[np.zeros(shape,bool) for _ in range(3)]
        self.run=[np.zeros(shape) for _ in range(3)]
        self.history=[]
        self.number=0

    def observe(self,rainRate,speed,dt,record):
        if not 0<dt<np.inf:
            raise ValueError('event duration')
        masks=eventMasks(rainRate,speed)
        if self.number==0:
            self.initial=[np.packbits(m) for m in masks]
        for j,mask in enumerate(masks):
            record['onsets'][j]+=mask & ~self.open[j] & (self.number>0)
            record['hours'][j]+=mask*(dt/3600)
            self.run[j]=(self.run[j]+dt)*mask
            self.open[j]=mask
            np.maximum(record['longest'][j],self.run[j]/3600,out=record['longest'][j])
        self.number+=1
        self.history.append(np.packbits(masks))

    @staticmethod
    def empty(shape):
        return {key:np.zeros((3,*shape)) for key in ('onsets','hours','longest')}


def energy_bound(rate,height,density):
    """All fall power transferred to a stationary air stream. Not a gust measurement."""
    return np.cbrt(2*G*height*rate/(3600*density))
