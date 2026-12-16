"""Prescribed AFGL column, capacity in kg/m², flux in kg/m²/s."""
from pathlib import Path
import json
import numpy as np

PROFILES=json.loads((Path(__file__).parent/'profiles.json').read_text())
G=9.80665
CE=.0012
ZERO=273.15
DAY=86400.


def saturation(t):
    if not (np.all(t>123) and np.all(t<332)):
        raise ValueError('outside vapor-pressure domain')
    log=np.log(t)
    ice=9.550426-5723.265/t+3.53068*log-.00728332*t
    liquid=(54.842763-6763.22/t-4.210*log+.000367*t+
            np.tanh(.0415*(t-218.8))*(53.878-1331.22/t-9.44523*log+.014025*t))
    return np.exp(np.where(t<ZERO,ice,liquid))


def specific(t,p):
    e=saturation(t)
    if np.any(e>=p):
        raise ValueError('invalid pressure')
    return .622*e/(p-.378*e)


class Column:
    def __init__(self,z,thermal,summer,speed):
        if not (np.all(z>=0) and np.all(z<20) and np.all((thermal>=0)&(thermal<=1))
                and np.all((summer>=0)&(summer<=1)) and np.all(speed>=0)):
            raise ValueError('invalid physical input')
        lat=90*(1-thermal)**(1/1.18)
        middle=np.clip((lat-15)/30,0,1)
        high=np.clip((lat-45)/15,0,1)
        def interp(key,j):
            def value(band):
                return PROFILES[band][key][j]
            def season(band):
                return summer*value(band+'s')+(1-summer)*value(band+'w')
            return ((1-middle)*value('t')+(middle-high)*season('m')+high*season('s'))
        def level(j):
            return interp('K',j),100*interp('hPa',j)
        t,p=level(0)
        self.capacity=np.zeros_like(z,dtype=float)
        self.t,self.p=t.copy(),p.copy()
        for j in range(20):
            top,pt=level(j+1)
            f=np.clip(z-j,0,1)
            low=t+(top-t)*f
            pl=p+(pt-p)*f
            self.capacity+=(pl-pt)*(specific(low,pl)+specific(top,pt))/(2*G)
            self.t=np.where(z>=j,low,self.t)
            self.p=np.where(z>=j,pl,self.p)
            t,p=top,pt
        self.exchange=self.p/(287.05*self.t)*CE*speed
        self.potential=self.exchange*specific(self.t,self.p)
        if not (np.all(self.capacity>0) and np.isfinite(self.potential).all()):
            raise ValueError('column')
        self.speed=speed

    def fraction(self,dt):
        return -np.expm1(-self.potential*dt/self.capacity)


def air(flow,dt,q,cap,liquid,fraction):
    # Old vapor can exceed the new seasonal capacity before advection.
    start=np.minimum(q,cap)
    dew=q-start
    evaporation=np.minimum(liquid,(cap-start)*fraction)
    moved,export=flow.advance(start+evaporation,dt)
    vapor=np.minimum(moved,cap)
    fall=dew+(moved-vapor)
    return vapor,evaporation,fall,export
