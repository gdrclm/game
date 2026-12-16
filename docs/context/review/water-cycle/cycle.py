"""One closed hydrological state. Stocks are kg per unit total cell area."""
from dataclasses import dataclass
import numpy as np
from transport import digest
from thermo import DAY,ZERO,air

@dataclass
class State:
    vapor: np.ndarray
    liquid: np.ndarray
    snow: np.ndarray
    land: np.ndarray
    stream: np.ndarray

    @classmethod
    def initial(cls,water):
        zero=np.zeros_like(water,dtype=float)
        return cls(zero.copy(),np.array(water,dtype=float),zero.copy(),zero.copy(),zero.copy())

    def clone(self):
        return State(*(v.copy() for v in vars(self).values()))

    def signature(self):
        return digest(*vars(self).values())

    def stocks(self):
        return {k:float(v.sum()) for k,v in vars(self).items()}

    def check(self,total):
        if any(not np.isfinite(a).all() or a.min()<0 for a in vars(self).values()):
            raise ValueError('invalid reservoir')
        residual=sum(self.stocks().values())-total
        if abs(residual)>1e-9*max(1,total):
            raise ArithmeticError('water budget')
        return float(residual)


class Terrain:
    def __init__(self,flow,wet,surface,down):
        if flow.open or flow.periodic:
            raise ValueError('season requires closed edges')
        self.flow=flow
        self.wet=np.array(wet,float)
        if not (wet.shape==surface.shape==down.shape==flow.shape and
                np.all((wet>=0)&(wet<=1)) and np.isfinite(surface).all()):
            raise ValueError('grid')
        self.water=surface<=0
        self.donor=np.flatnonzero(down>=0)
        self.receiver=down.ravel()[self.donor]
        self.sink=(down<0)&~self.water
        if (down.min() < -1 or down.max()>=down.size or
            np.any(surface.ravel()[self.donor]<=np.maximum(0,surface.ravel()[self.receiver]))):
            raise ValueError('non-descending drainage')
        y,x=np.divmod(self.donor,down.shape[1])
        v,u=np.divmod(self.receiver,down.shape[1])
        if np.any(np.maximum(abs(y-v),abs(x-u))!=1):
            raise ValueError('nonlocal drainage')
        self.tau=flow.dx*np.hypot(y-v,x-u) # route speed 1 m/s


def season(state,grid,col,seconds=90*DAY,maxdt=DAY/4):
    """Update reservoirs in place. Never use seasonal totals as initial water."""
    f=grid.flow
    if not (seconds>0 and maxdt>0 and state.vapor.shape==grid.wet.shape):
        raise ValueError('season')
    steps=int(np.ceil(seconds/min(f.limit,maxdt)))
    dt=seconds/steps
    if dt>f.limit:
        steps+=1
        dt=seconds/steps
    total=sum(state.stocks().values())
    state.check(total)
    warm=col.t>=ZERO
    frac=col.fraction(dt)*warm
    thaw=col.exchange*(1004/334000)*np.maximum(0,col.t-ZERO)*dt
    area=grid.wet
    src=grid.donor
    decay=-np.expm1(-dt/grid.tau)
    p,e,s,m,h,returned,run=[np.zeros_like(state.vapor) for _ in range(7)]
    worst=0.
    for _ in range(steps):
        # Split potential by exposed area. An exhausted tile cannot borrow water.
        demand=np.maximum(col.capacity-state.vapor,0)*frac
        ocean=np.minimum(state.liquid,area*demand)
        ground=np.minimum(state.land,(1-area)*demand)
        q,taken,fall,lost=air(f,dt,state.vapor,col.capacity,ocean+ground,frac)
        # Distribute any last-bit reduction in the shared cap without overdraft.
        ocean=np.minimum(ocean,taken)
        ground=np.minimum(ground,taken-ocean)
        state.liquid-=ocean
        state.land-=ground
        state.vapor=q
        if lost:
            raise ArithmeticError('open air boundary')
        solid=fall*(~warm)
        state.snow+=solid
        melt=np.minimum(thaw,state.snow)
        state.snow-=melt
        fluid=fall-solid+melt
        state.liquid+=area*fluid
        state.land+=(1-area)*fluid
        # Both exports are taken from the old routing stage before any arrivals.
        old=state.stream.ravel()
        film=state.land.ravel()
        send=old[src]*decay
        enter=film[src]*decay
        old[src]-=send
        film[src]-=enter
        old[src]+=enter
        arrival=np.bincount(grid.receiver,weights=send,minlength=old.size).reshape(q.shape)
        to_water=np.where(grid.water,arrival,0.)
        state.liquid+=to_water
        # Local depressions store incoming flow, continuing paths route it.
        old[src]+=arrival.ravel()[src]
        state.land+=np.where(grid.sink,arrival,0.)
        p+=fall
        e+=taken
        s+=solid
        m+=melt
        h+=q/col.capacity
        returned+=to_water
        run.ravel()[src]+=send
        worst=max(worst,abs(state.check(total)))
    return dict(precip=p,evap=e,snowfall=s,melt=m,rh=h/steps,returned=returned,
                runoff=run,steps=steps,dt=dt,maxError=worst)
