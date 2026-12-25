"""Two pressure fractions on the archived air-balanced grid. Units kg/m², s."""
from dataclasses import dataclass
import numpy as np
from pin import columns,DX,KM,DAY,SHAPE,digest
from carrier import PROFILES,G,specific,ZERO
from cycle import State

LOW=1/8


def lower_fraction(z,l,c,a):
    # Partition D's existing trapezoidal integral, interpolating specific
    # humidity linearly in pressure within each clipped quadrature interval.
    lat=90*(1-l)**(1/1.18)
    m=np.clip((lat-15)/30,0,1)
    h=np.clip((lat-45)/15,0,1)
    north=np.arange(z.shape[0])[:,None]<=l[:,0].argmax()
    def level(j):
        def mix(key,s):
            def at(k):
                return PROFILES[k][key][j]
            def band(k):
                return s*at(k+'s')+(1-s)*at(k+'w')
            return (1-m)*at('t')+(m-h)*band('m')+h*band('s')
        return 100*mix('hPa',.5),[mix('K',np.where(north,k,1-k)) for k in (0.,.5,1.,.5)]
    p,t=level(0)
    split=c[0].p-LOW*a*G
    sums=[np.zeros_like(a) for col in c]
    for j in range(20):
        pt,top=level(j+1)
        f=np.clip(z-j,0,1)
        pl=p+f*(pt-p)
        dp=np.maximum(pl-np.maximum(pt,split),0)
        frac=np.divide(dp,pl-pt,out=np.zeros_like(dp),where=pl>pt)
        for k,col in enumerate(c):
            q0=specific(t[k]+f*(top[k]-t[k]),pl)
            q1=specific(top[k],pt)
            sums[k]+=dp*(q0+.5*frac*(q1-q0))/G
        p,t=pt,top
    result=[x/col.capacity for x,col in zip(sums,c)]
    assert all((v>0).all() and (v<1).all() for v in result)
    return result


@dataclass
class Layers(State):
    # 'vapor' inherited from State here denotes only the lower box.
    upper: np.ndarray

    def clone(self):
        return Layers(*(v.copy() for v in vars(self).values()))

    @classmethod
    def split(cls,s,b):
        return cls(s.vapor*b,s.liquid.copy(),s.snow.copy(),s.land.copy(),s.stream.copy(),s.vapor*(1-b))


class Exchange:
    def __init__(self,cap,b,dt,tau):
        if not (tau>=0 and 0<dt<np.inf and np.isfinite(cap).all() and
                (cap>0).all() and (b>0).all() and (b<1).all()):
            raise ValueError('exchange')
        self.cap=cap
        self.b=b
        self.lo=cap*b
        self.hi=cap*(1-b)
        self.dt=dt
        self.relax=1. if tau==0 else -np.expm1(-.5*dt/tau)
        self.up=self.relax*(1-b)
        self.down=self.relax*b

    def mix(self,lo,hi):
        # Exponential of the conservative two-box operator. Convex and positive.
        return lo*(1-self.up)+hi*self.down,hi*(1-self.down)+lo*self.up

    def advance(self,flow,lo,hi,source):
        # Seasonal jumps are handled at the new season's first step. No latent
        # supersaturation is carried to the next transport or seasonal snapshot.
        x,y=self.mix(lo,hi)
        excess=np.maximum(x-self.lo,0)+np.maximum(y-self.hi,0)
        x=np.minimum(x,self.lo)
        y=np.minimum(y,self.hi)
        # Surface input enters below. Share during the first half-exchange;
        # never withdraw more water than can be held by the two boxes.
        allowed=np.maximum(0,(self.lo-x)/(1-self.up))
        if self.relax:
            allowed=np.minimum(allowed,np.maximum(0,(self.hi-y)/self.up))
        take=np.minimum(source,allowed)
        x+=take*(1-self.up)
        y+=take*self.up
        if hasattr(flow,'advect_layers'):
            x,y=flow.advect_layers(x,y,self.lo,self.hi,self.dt)
        else:
            x,lost=flow.advance(x,self.dt)
            y,other=flow.advance(y,self.dt)
            if lost or other:
                raise ValueError('external reservoir required')
        x,y=self.mix(x,y)
        excess+=np.maximum(x-self.lo,0)+np.maximum(y-self.hi,0)
        return np.minimum(x,self.lo),np.minimum(y,self.hi),take,excess


def integrate(s,g,c,b,n,tau):
    dt=90*DAY/n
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
        x,y,taken,fall=op.advance(g.flow,s.vapor,s.upper,ocean+ground)
        share=np.divide(taken,ocean+ground,out=np.zeros_like(taken),where=(ocean+ground)>0)
        s.liquid-=np.minimum(ocean,ocean*share)
        s.land-=np.minimum(ground,ground*share)
        s.vapor,s.upper=x,y
        snow=fall*(~warm)
        s.snow+=snow
        released=np.minimum(thaw,s.snow)
        s.snow-=released
        occupancy+=s.snow>0
        fluid=fall-snow+released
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
        p+=fall
        e+=taken
        solid+=snow
        melt+=released
        rh+=(x+y)/c.capacity
        ret+=to_water
        run.ravel()[src]+=send
        worst=max(worst,abs(s.check(total)))
    return dict(precip=p,rain=p-solid,snowfall=solid,evap=e,melt=melt,rh=rh/n,
                snowDays=occupancy/n*90,
                returned=ret,runoff=run,demand=c.potential*warm*90*DAY),worst
