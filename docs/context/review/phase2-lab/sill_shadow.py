"""A finite saturated pulse over mirrored topography, with no external water."""
from types import SimpleNamespace
import json
import numpy as np
from simulation import Planet,Clock,SHAPE,DAY,KM
from condensable import Limited
from exchange4 import Overturn


def fixture(p,side,km,unit):
    y,x=np.indices(SHAPE)
    z=np.where((y>=48)&(y<80)&((x==63)|(x==64)),km/KM,0.)
    wind=dict(xValues=np.full(x.size,side),yValues=np.zeros(x.size),magnitudeValues=np.full(x.size,unit))
    return Limited(p,z,wind,segments=16)


def test(d,side,stepCount,source=True,overturn=True):
    # All steps fall wholly inside the first (constant) quarter.
    assert 0<stepCount<d.n and not d.calendar[0].any()
    f=d.flow
    clock=Clock(SHAPE)
    f.bind(clock,d)
    dt=10*DAY/stepCount
    assert dt<=f.limit
    c,b,parts,mass=d.thermal.column(0.,dt)
    op=Overturn(c,b,dt,parts if overturn else [],SimpleNamespace())
    j,i=np.indices(SHAPE)
    k=63-i if side<0 else i-64
    pulse=(k>=-12)&(k<=-4)&(j>=54)&(j<74)&source
    lo,hi=op.lo*pulse,op.hi*pulse
    dry=np.zeros_like(lo)
    initial=float((lo+hi).sum())
    rain=dry.copy()
    behind=(k>0)&(k<64)
    stock=0.
    worst=0.
    for _ in range(stepCount):
        lo,hi,taken,j1=op.advance(f,lo,hi,dry)
        assert not taken.any() and j1.min()>=0 and min(lo.min(),hi.min())>=0.
        rain+=j1
        vap=lo+hi
        stock+=vap[behind].sum()
        worst=max(worst,float(abs((vap+rain).sum()-initial)/max(initial,1.)))
        clock.number+=1
    assert worst<1.e-11
    if not source or not f.rate.any():
        assert not stock and not rain[behind].any()
    def fraction(field,mask=True):
        return float(field[mask].sum()/max(initial,1.))
    return dict(steps=stepCount,dt=dt,overturn=overturn,source=source,side=side,
                transport=f.key,km=float(d.thermal.z.max()),initialKgM2Sum=initial,error=worst,
                leeMean=float(stock/(stepCount*max(initial,1.))),leeFinal=fraction(vap,behind),
                before=fraction(rain,(k<-1)&(k>=-64)),up=fraction(rain,k==-1),
                summit=fraction(rain,k==0),lee=fraction(rain,behind),total=fraction(rain),
                convection=fraction(op.amount),unsaturatedMass=fraction(vap))


def experiment():
    p=Planet()
    cases={(side,km,unit):fixture(p,side,km,unit) for side,km,unit in
           [(1,0,1.),(1,3,1.),(-1,0,1.),(-1,3,1.),(1,3,0.)]}
    count=int(np.ceil(max(d.n for d in cases.values())/9))
    rows=[]
    for (side,km,unit),driver in cases.items():
        if not unit:
            rows.append(test(driver,side,count))
            continue
        for n in (count,count*2):
            for ot in (False,True):
                rows.append(test(driver,side,n,overturn=ot))
        rows.append(test(driver,side,count,source=False))
    return dict(format='sill-shadow-1',ticks=count,baselines=rows)


if __name__=='__main__':
    print(json.dumps(experiment(),indent=1,allow_nan=False))
