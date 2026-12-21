"""Prescribed sub-grid precipitation residence times on the shared spherical graph."""
from dataclasses import dataclass
from types import SimpleNamespace
import numpy as np
from pin import KM,SHAPE,columns,digest,DAY
from vertical import lower_fraction,Exchange,ZERO
from cloud import Cloud,Transfer
from sphere import Flow,N


@dataclass
class State(Cloud):
    lake: np.ndarray

    @classmethod
    def initial(cls,water):
        zero=lambda:np.zeros_like(water,dtype=float)
        return cls(zero(),water.copy(),*(zero() for _ in range(7)))

    def clone(self):
        return State(*(v.copy() for v in vars(self).values()))


def transfer(dt,temperature,snowtime=1000.,convert=1000.,order='uniform'):
    # Two propagators, selected at the donor before advection. No extra
    # cloud class or resampling when particles cross a freezing boundary.
    warm=Transfer(dt,convert,300.,order)
    if snowtime==300.:
        return warm
    cold=Transfer(dt,convert,snowtime,order)
    for k in ('moving','remain','converted'):
        a=getattr(warm,k)
        b=getattr(cold,k)
        setattr(warm,k,np.where(temperature<ZERO,b[...,None,None],a[...,None,None]))
    return warm


def atmosphere(p,z,w,legacy=False,latitude=True):
    ids=np.arange(N)
    if not legacy:
        lon=np.arctan2(p.xyz[:,1],p.xyz[:,0])
        x=np.rint(255*(.5+lon/(2*np.pi))).astype(int)
        y=np.rint(127*(.5-p.lat/np.pi)).astype(int)
        ids=x+256*y
    u,v,s=[np.asarray(w[k+'Values'])[ids] for k in ('x','y','magnitude')]
    speed=(5*s).reshape(SHAPE)
    wind=(p.east*u[:,None]+p.south*v[:,None])*(5*s/np.hypot(u,v))[:,None]
    thermal=(1-(abs(p.lat)/(np.pi/2))**1.18).reshape(SHAPE) if latitude else np.ones(SHAPE)
    h=np.maximum(0,z)*KM
    a,c=columns(h,thermal,speed)
    b=lower_fraction(h,thermal,c,a)
    q,info=p.project(a,wind)
    flow=Flow(p,a,q)
    n=int(np.ceil(90*DAY/min(flow.limit,DAY/4)))
    dt=90*DAY/n
    adv,_=flow.advance(a,dt)
    err=float(np.max(abs(adv/a-1)))
    assert err<1e-10
    info.update(A=digest(a),relativeError=err,maxCFL=float(dt*flow.rate.max()),
        T=digest(*[k.t for k in c]),wind=digest(wind),addresses=digest(ids))
    return flow,c,b,info,n


def grid(p,z,flow,wet):
    down,tau=p.drainage(z)
    donors=np.flatnonzero(down>=0)
    return SimpleNamespace(flow=flow,donor=donors,receiver=down.ravel()[donors],
                           wet=wet,water=z<=0,sink=(down<0)&(z>0),tau=tau,down=down)


def integrate(s,g,c,b,n,basins,fall=1000.,fast=False,convert=1000.,order="uniform"):
    dt=90*DAY/n
    kernel=None if fast else transfer(dt,c.t,fall,convert,order)
    spill=np.zeros_like(s.lake)
    inundated=s.lake>0
    tau=1000.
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
        wet=s.lake>0
        ground=np.minimum(s.land,(1-area)*demand)
        ground[wet]=0
        lake=np.minimum(s.lake,(1-area)*demand)
        x,y,taken,formed=op.advance(g.flow,s.vapor,s.upper,ocean+ground+lake)
        share=np.divide(taken,ocean+ground+lake,out=np.zeros_like(taken),where=(ocean+ground+lake)>0)
        s.liquid-=np.minimum(ocean,ocean*share)
        s.land-=np.minimum(ground,ground*share)
        s.lake-=np.minimum(lake,lake*share)
        s.vapor,s.upper=x,y
        if fast:
            converted=formed+s.cloud
            deposited=converted+s.falling
            s.cloud.fill(0.)
            s.falling.fill(0.)
        else:
            s.cloud,s.falling,deposited,converted=kernel.advance(g.flow,s.cloud,s.falling,formed)
        condensation+=formed
        conversion+=converted
        snow=deposited*(~warm)
        s.snow+=snow
        released=np.minimum(thaw,s.snow)
        s.snow-=released
        occupancy+=s.snow>0
        fluid=deposited-snow+released
        s.liquid+=area*fluid
        s.land+=np.where(wet,0.,(1-area)*fluid)
        s.lake+=wet*(1-area)*fluid
        old=s.stream.ravel()
        film=s.land.ravel()
        send=old[src]*decay
        enter=film[src]*decay*(~wet.ravel()[src])
        old[src]-=send
        film[src]-=enter
        old[src]+=enter
        arrival=np.bincount(g.receiver,weights=send,minlength=old.size).reshape(x.shape)
        to_water=np.where(g.water,arrival,0.)
        s.liquid+=to_water
        s.lake+=arrival*wet
        arrival[wet]=0.
        old[src]+=arrival.ravel()[src]
        s.land+=np.where(g.sink,arrival,0.)
        if basins is not None:
            delivered=basins.route(s.lake,s.land,s.liquid)
            spill+=delivered
            ret+=delivered
            inundated|=s.lake>0
        p+=deposited
        e+=taken
        solid+=snow
        melt+=released
        rh+=(x+y)/c.capacity
        ret+=to_water
        run.ravel()[src]+=send
        worst=max(worst,abs(s.check(total)))
    terminal=np.zeros_like(run)
    terminal.ravel()[src]=run.ravel()[src]*g.water.ravel()[g.receiver]
    assert np.isclose(terminal.sum()+spill.sum(),ret.sum(),atol=1e-9,rtol=1e-10)
    return dict(spill=spill,terminal=terminal,inundated=inundated.astype(float),condensation=condensation,conversion=conversion,precip=p,rain=p-solid,snowfall=solid,evap=e,melt=melt,rh=rh/n,
                snowDays=occupancy/n*90,
                returned=ret,runoff=run,demand=c.potential*warm*90*DAY),worst
