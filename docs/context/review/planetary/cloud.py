"""Experimental moving water phases on a common equal-area carrier (kg/m², s)."""
from dataclasses import dataclass
import numpy as np
from scipy.linalg import expm
from vertical import Layers, Exchange, DAY, ZERO

CONVERT = 1000.
FALL = 300.


@dataclass
class Cloud(Layers):
    cloud: np.ndarray
    falling: np.ndarray

    @classmethod
    def split(cls,s,b):
        if isinstance(s,Layers):
            raise ValueError('split the original State only once')
        return cls(*vars(Layers.split(s,b)).values(),np.zeros_like(s.vapor),np.zeros_like(s.vapor))

    def clone(self):
        return Cloud(*(v.copy() for v in vars(self).values()))


class Transfer:
    """Linear two-stage survival and fractional travel under one upwind CFL step."""
    def __init__(self,dt,convert=CONVERT,fall=FALL,order='uniform'):
        if not (0<dt<np.inf and 0<convert and 0<fall and order in ('uniform','early','late')):
            raise ValueError('cloud parameters')
        self.dt=dt
        # Nondimensional time [0,1]. Track mass and first travel-time moment
        # for suspended, falling and deposited water. Deposits stop moving.
        a,b=dt/convert,dt/fall
        m=np.zeros((7,7))
        m[3:6,3:6]=m[:3,:3]=[[-a,0,0],[a,-b,0],[0,b,0]]
        m[3,0]=m[4,1]=m[0,6]=1
        e=expm(m)[:6,[0,1,6]]
        if order=='early':
            e[:,2]=e[:,0]
        if order=='late':
            e[:,2]=[1,0,0,0,0,0]
        stored=e[:3]
        moved=e[3:]
        if not (np.allclose(stored.sum(axis=0),1,atol=1e-12,rtol=0) and
                np.min(moved)>=-1e-13 and np.min(stored-moved)>=-1e-13):
            raise ArithmeticError('cloud transfer matrix')
        self.remain=np.maximum(stored-moved,0)
        self.moving=np.maximum(moved,0)
        self.converted=np.maximum(1-stored[0],0)

    def advance(self,flow,cloud,falling,source):
        def mix(coeff):
            x,y,z=coeff
            return x*cloud+y*falling+z*source
        values=[]
        for still,moving in zip(self.remain,self.moving):
            q,lost=flow.advance(mix(moving),self.dt)
            if lost:
                raise ValueError('external flux')
            values.append(q+mix(still))
        # Attribution at the start cell of a step. Old falling stock never converts again.
        return *values,self.converted[0]*cloud+self.converted[2]*source


def integrate(s,g,c,b,n,tau,fast=False,convert=CONVERT,fall=FALL,order="uniform"):
    dt=90*DAY/n
    transfer=None if fast else Transfer(dt,convert,fall,order)
    condensation=np.zeros_like(s.vapor)
    conversion=np.zeros_like(s.vapor)
    op=Exchange(c.capacity,b,dt,tau)
    total=sum(s.stocks().values())
    warm=c.t>=ZERO
    frac=c.fraction(dt)*warm
    thaw=c.exchange*(1004/334000)*np.maximum(0,c.t-ZERO)*dt
    area=g.wet
    src=g.donor
    decay=-np.expm1(-dt/g.tau)
    p,e,solid,melt,rh,ret,run=[np.zeros_like(s.vapor) for _ in range(7)]
    occupancy=np.zeros_like(s.vapor)
    worst=0.
    for _ in range(n):
        demand=np.maximum(c.capacity-(s.vapor+s.upper),0)*frac
        ocean=np.minimum(s.liquid,area*demand)
        ground=np.minimum(s.land,(1-area)*demand)
        x,y,taken,formed=op.advance(g.flow,s.vapor,s.upper,ocean+ground)
        share=np.divide(taken,ocean+ground,out=np.zeros_like(taken),where=(ocean+ground)>0)
        s.liquid-=np.minimum(ocean,ocean*share)
        s.land-=np.minimum(ground,ground*share)
        s.vapor,s.upper=x,y
        if fast:
            converted=formed+s.cloud
            deposited=converted+s.falling
            s.cloud.fill(0.)
            s.falling.fill(0.)
        else:
            s.cloud,s.falling,deposited,converted=transfer.advance(g.flow,s.cloud,s.falling,formed)
        condensation+=formed
        conversion+=converted
        snow=deposited*(~warm)
        s.snow+=snow
        released=np.minimum(thaw,s.snow)
        s.snow-=released
        occupancy+=s.snow>0
        fluid=deposited-snow+released
        s.liquid+=area*fluid
        s.land+=(1-area)*fluid
        old=s.stream.ravel()
        film=s.land.ravel()
        send=old[src]*decay
        enter=film[src]*decay
        old[src]-=send
        film[src]-=enter
        old[src]+=enter
        arrival=np.bincount(g.receiver,weights=send,minlength=old.size).reshape(x.shape)
        to_water=np.where(g.water,arrival,0.)
        s.liquid+=to_water
        old[src]+=arrival.ravel()[src]
        s.land+=np.where(g.sink,arrival,0.)
        p+=deposited
        e+=taken
        solid+=snow
        melt+=released
        rh+=(x+y)/c.capacity
        ret+=to_water
        run.ravel()[src]+=send
        worst=max(worst,abs(s.check(total)))
    return dict(condensation=condensation,conversion=conversion,precip=p,rain=p-solid,snowfall=solid,evap=e,melt=melt,rh=rh/n,
                snowDays=occupancy/n*90,
                returned=ret,runoff=run,demand=c.potential*warm*90*DAY),worst
