"""Post-run controls. Keep the primary laws, receipts and annual maps unchanged."""
from pathlib import Path
import numpy as np
from worlds import model,PAIRS,SHAPE,DX
from cycle import season
from thermo import DAY
from transport import Flow,digest
import sys,json


def run(src,data,i):
    info,g,cols,st,z,fields=model(src,i)
    seed=info['seed']
    a=np.load(data/f'{seed}.npz')
    p=a['precip']
    wet=a['wet']
    frozen=a['demand']==0
    cold=(z>0)&(a['t']<.28)&(wet>=.52)
    # Probe the singular projection without adding any water to the state.
    all_potential=sum(c.potential*90*DAY for c in cols)
    ref=p/(p+all_potential)
    # Uniform saturated column. No terrain, no gradient in capacity, no exchange.
    # Measure convergence-induced excess before and after removing only the X wall.
    wind=fields['prevailingWindField']
    u,v=[np.asarray(wind[k+'Values']).reshape(SHAPE) for k in ('x','y')]
    speed=cols[0].speed
    uniform=np.ones_like(z)
    periodic=Flow.centered(speed*u/np.hypot(u,v),speed*v/np.hypot(u,v),DX,'periodic')
    periodic.speed[2][-1,:]=0
    periodic.speed[3][0,:]=0
    periodic.rate=sum(periodic.speed)/DX
    periodic.limit=1/periodic.rate.max()
    dt=min(g.flow.limit,periodic.limit,DAY/4)
    def excess(flow):
        moved,lost=flow.advance(uniform,dt)
        assert not lost and abs(float(moved.sum()-uniform.sum()))<1e-10
        x=np.maximum(moved-1,0)
        return dict(total=float(x.sum()),xWall=float(x[:,[0,-1]].sum()),max=float(x.max()))
    # Halve time step in the complete closed cycle. Report discrepancies without
    # tuning or changing the baseline duration.
    fresh=st.clone()
    initial=sum(st.stocks().values())
    for y in range(3):
        rain=np.zeros_like(z)
        for col in cols:
            r=season(st,g,col,maxdt=90*DAY/(2*np.ceil(90*DAY/dt)))
            rain+=r['precip']
    st.check(initial)
    def metric(m):
        return dict(mean=float(m.mean()),peak=float(m.max()),top328=float(np.sort(m.ravel())[-328:].sum()/m.sum()),
                    edge=float(m[:,[0,-1]].sum()/m.sum()),peakYX=[int(x) for x in np.unravel_index(m.argmax(),SHAPE)])
    closed=excess(g.flow)
    # Sensitivity only. Wrap the atmosphere in X. No watercourse crosses
    # the seam. Use the same time partition as the original run.
    assert min(g.flow.limit,periodic.limit)>=DAY/4
    g.flow=periodic
    for _ in range(3):
        wrapped=np.zeros_like(z)
        for col in cols:
            wrapped+=season(fresh,g,col)['precip']
    fresh.check(initial)
    return dict(seed=seed,periodicXYear=metric(wrapped),controlClosed=closed,controlPeriodicX=excess(periodic),
        frozenColdWet=int((frozen&cold).sum()),frozenBelow1=int((frozen&cold&(p<1)).sum()),
        frozenStillWet=int((frozen&cold&(ref>=.52)).sum()),
        annual=metric(p),halfStep=metric(rain),relativeL1=float(abs(rain-p).sum()/p.sum()),
        hash=digest(rain,ref))


if __name__=='__main__':
    print(json.dumps(run(Path(sys.argv[1]),Path(sys.argv[2]),int(sys.argv[3])),indent=1))
