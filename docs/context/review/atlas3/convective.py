"""Diagnostic moist-static-energy relaxation in a prescribed atmosphere (SI)."""
import numpy as np
from pin import columns,KM,SHAPE,DAY,digest
from vertical import G,specific,ZERO,Exchange,LOW
from weather import transfer

CP=1004.
LV=2.5e6


def onset(c,top,mass,depth,dt):
    # A well-mixed parcel must both saturate on dry ascent and have
    # positive buoyancy potential at the prescribed lifted level.
    dry=c.t-depth*G/CP
    threshold=np.maximum(specific(dry,top.p),
        specific(top.t,top.p)+(CP*(top.t-c.t)+G*depth)/LV)
    rate=np.where(c.t>=ZERO,c.exchange/mass,0.)
    return mass*threshold,-np.expm1(-dt*rate)


def profiles(p,z,cols,n,depth=3000.):
    thermal=(1-(abs(p.lat)/(np.pi/2))**1.18).reshape(SHAPE)
    h=np.maximum(z,0)*KM
    a,_=columns(h,thermal,cols[0].speed)
    _,top=columns(h+depth/1000,thermal,cols[0].speed)
    return [onset(c,t,a*LOW,depth,90*DAY/n) for c,t in zip(cols,top)]


class Moist(Exchange):
    def __init__(self,c,b,dt,tau,forcing,g):
        super().__init__(c.capacity,b,dt,tau)
        self.trigger,self.part=forcing
        self.g=g
        self.amount,self.count,self.duration=[np.zeros_like(c.t) for _ in range(3)]
        if not hasattr(g,'active'):
            g.active=np.zeros_like(c.t,dtype=bool)

    def advance(self,flow,x,y,supply):
        lo,hi,taken,j=super().advance(flow,x,y,supply)
        moved=np.maximum(lo-self.trigger,0)*self.part
        active=moved>0
        if hasattr(self.g,'history'):
            self.g.history.append(np.packbits(active))
        self.count+=active & ~self.g.active
        self.duration+=active
        self.g.active=active
        self.amount+=moved
        return lo-moved,hi,taken,j+moved


def integrate(s,g,c,b,n,basins,forcing,fall=1000.,fast=False,convert=1000.,order="uniform"):
    dt=90*DAY/n
    kernel=None if fast else transfer(dt,c.t,fall,convert,order)
    spill=np.zeros_like(s.lake)
    inundated=s.lake>0
    tau=1000.
    condensation=np.zeros_like(s.vapor)
    conversion=np.zeros_like(s.vapor)
    op=Moist(c,b,dt,tau,forcing,g)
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
    return dict(convective=op.amount,starts=op.count,activeSeconds=op.duration*dt,
                spill=spill,terminal=terminal,inundated=inundated.astype(float),condensation=condensation,conversion=conversion,precip=p,rain=p-solid,snowfall=solid,evap=e,melt=melt,rh=rh/n,
                snowDays=occupancy/n*90,
                returned=ret,runoff=run,demand=c.potential*warm*90*DAY),worst
