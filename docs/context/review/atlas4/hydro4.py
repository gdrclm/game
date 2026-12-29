"""One conservative seasonal transition. No clipping storage, adding water or renormalizing."""
import numpy as np
from settings import VERSION
from pin import DAY, digest
from weather import transfer, ZERO
from exchange4 import Snow, Overturn, Clock, FUSION, CP, LS, LV, energy_bound


def kahan(total,error,value):
    diff=value-error
    nxt=total+diff
    error[:]=(nxt-total)-diff
    total[:]=nxt


def integrate(s,g,c,b,n,basins,forcing,air,clock,snowExchange=True,fast=False,compensate=True,steps=None):
    if steps is None:
        steps=n
    if not isinstance(steps,int) or not 1<=steps<=n:
        raise ValueError("invalid number of integration steps")
    dt=90*DAY/n
    if dt>g.flow.limit:
        raise ValueError('CFL')
    kernel=None if fast else transfer(dt,c.t)
    # An explicitly supplied laboratory column owns both uptake and partition.
    # Historical simulations have neither a column override nor a change of arithmetic.
    column=getattr(g,'column_operation',None)
    op=(Overturn if column is None else column)(c,b,dt,forcing,g)
    ice=Snow(c,air,dt)
    total=sum(s.stocks().values())
    warm=c.t>=ZERO
    frac=c.fraction(dt)*warm
    src=g.donor
    decay=-np.expm1(-dt/g.tau)
    area=g.wet
    # Mean fluxes are per area of the whole cell. No duplicate snow/lake/film supply.
    sums={k:np.zeros_like(s.snow) for k in (
        'sublimation','evap','demand','airDeficit','sensible','heatUsed','precip','snowfall',
        'melt','saturation','runoff','runoffSquared','streamDays','lakeDays','lakeEvap',
        'filmEvap','snowDays','conversion','condensation','returned','spill','maxRate')}
    heat_error=np.zeros_like(s.snow)
    budget_error=np.zeros_like(s.snow)
    events=Clock.empty(s.snow.shape)
    wet=s.lake>0
    inundated=wet.copy()
    worst=0.
    for _ in range(steps):
        covered=(s.snow>0) if snowExchange else np.zeros_like(warm)
        sublimating,energy,ts=ice.request(s.vapor,s.snow) if snowExchange else (np.zeros_like(s.snow),ice.heat,None)
        if snowExchange:
            assert np.all(ts<=ZERO) and np.all(sublimating*LS<=energy+1e-8)
        deficit=(np.maximum(c.capacity-(s.vapor+s.upper),0)*frac if column is None
                 else op.request(s.vapor,s.upper,frac))*(~covered)
        sums['demand']+=c.potential*dt*warm*(~covered)
        sums['airDeficit']+=deficit
        ocean=np.minimum(s.liquid,area*deficit)
        ground=np.minimum(s.land,(1-area)*deficit)
        ground[wet]=0
        lake=np.minimum(s.lake,(1-area)*deficit)
        supply=ocean+ground+lake+sublimating
        x,y,taken,formed=op.advance(g.flow,s.vapor,s.upper,supply)
        share=np.divide(taken,supply,out=np.zeros_like(taken),where=supply>0)
        eo=np.minimum(ocean,ocean*share)
        eg=np.minimum(ground,ground*share)
        el=np.minimum(lake,lake*share)
        sub=np.minimum(sublimating,sublimating*share)
        assert np.max(abs(taken-eo-eg-el-sub))<1e-12
        s.liquid-=eo
        s.land-=eg
        s.lake-=el
        s.snow-=sub
        s.vapor,s.upper=x,y
        if fast:
            converted=formed+s.cloud
            deposited=converted+s.falling
            s.cloud.fill(0.)
            s.falling.fill(0.)
        else:
            s.cloud,s.falling,deposited,converted=kernel.advance(g.flow,s.cloud,s.falling,formed)
        snow=deposited*(~warm)
        s.snow+=snow
        # The air reservoir is prescribed. Only surplus heat above the melting
        # threshold remaining after sublimation is available for phase change.
        thaw=np.maximum(0,ice.heat-LS*sub)/FUSION
        released=np.minimum(thaw,s.snow)
        s.snow-=released
        cost=released*FUSION+LS*sub
        assert np.all(cost<=energy+1e-8) and np.all(released[~warm]==0)
        offered=energy*(covered|(released>0))
        if compensate:
            kahan(sums['heatUsed'],heat_error,cost)
            kahan(sums['sensible'],budget_error,offered)
        else:
            sums['heatUsed']+=cost
            sums['sensible']+=offered
        sums['snowDays']+=(s.snow>0)*(dt/DAY)
        sums['sublimation']+=sub
        sums['condensation']+=formed
        sums['conversion']+=converted
        sums['precip']+=deposited
        sums['snowfall']+=snow
        sums['evap']+=eo+eg+el
        sums['filmEvap']+=eg
        sums['lakeEvap']+=el
        sums['melt']+=released
        sums['saturation']+=(x+y)/c.capacity
        intensity=(deposited-snow)*(3600/dt)
        np.maximum(intensity,sums['maxRate'],out=sums['maxRate'])
        clock.observe(intensity,c.speed,dt,events)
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
        delivered=basins.route(s.lake,s.land,s.liquid)
        sums['spill']+=delivered
        sums['returned']+=to_water+delivered
        wet=s.lake>0
        inundated|=wet
        sums['lakeDays']+=wet*warm*(dt/DAY)
        sums['runoff'].ravel()[src]+=send
        sums['runoffSquared'].ravel()[src]+=send*send
        sums['streamDays'].ravel()[src]+=(send>0)*warm.ravel()[src]*(dt/DAY)
        worst=max(worst,abs(s.check(total)))
    sums['saturation']/=steps
    terminal=np.zeros_like(s.snow)
    terminal.ravel()[src]=sums['runoff'].ravel()[src]*g.water.ravel()[g.receiver]
    assert np.isclose(terminal.sum()+sums['spill'].sum(),sums['returned'].sum(),atol=1e-9,rtol=1e-10)
    assert np.all(op.amount*LV<=op.energy+1e-7)
    assert np.all(sums['evap']<=sums['airDeficit']+1e-8)
    sums.update(rain=sums['precip']-sums['snowfall'],convective=op.amount,availableEnergy=op.energy,
                activeSeconds=op.duration*dt,starts=op.count,terminal=terminal,inundated=inundated*1.,
                snow=s.snow.copy(),film=warm*s.land,lake=s.lake.copy(),open=warm*s.liquid,
                wetFraction=np.maximum(area,wet),temperature=c.t,windSpeed=c.speed,
                fallSpeedBound=energy_bound(sums['maxRate'],4000,c.p/(287.05*c.t)))
    for k,j in enumerate(('rain','gale','storm')):
        for metric,arr in events.items():
            sums[j+'_'+metric]=arr[k]
    assert all(np.isfinite(v).all() and v.min()>=-1e-10 for v in sums.values())
    return sums,worst


def signature(state,g,clock):
    return digest(*vars(state).values(),getattr(g,'active',np.zeros_like(state.snow,bool)),
                  *clock.open,*clock.run,clock.number)


def check_budget(prev,state,obs,total):
    stocks=state.stocks()
    size=state.snow.size
    delta={k:(stocks[k]-prev[k])/size for k in stocks}
    m={k:float(v.mean()) for k,v in obs.items()}
    e=m['evap']
    sub=m['sublimation']
    errors=dict(vapor=delta['vapor']+delta['upper']+m['condensation']-e-sub,
        suspended=delta['cloud']-m['condensation']+m['conversion'],
        falling=delta['falling']-m['conversion']+m['precip'],
        snow=delta['snow']-m['snowfall']+m['melt']+sub,
        liquid=delta['liquid']+delta['land']+delta['stream']+delta['lake']+e-m['rain']-m['melt'])
    assert len(stocks)==9 and max(map(abs,errors.values()))<1e-8
    return dict(means=m,stocks={k:v/size for k,v in stocks.items()},
                residual=state.check(total)/total,balances=errors)
