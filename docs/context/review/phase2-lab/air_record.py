"""Integrate coincident vapour and temperature; a separate receipt for a new native climate."""
import numpy as np
from ledger5 import Ledger,confirm_version,NAMES,content,observed_t
from transit import VERSION
from simulation import save,emit,N
from proof4 import fingerprint

FORMAT='layer-water-clock-1'
BLOCKS=9


def span(i,n):
    # One tick spans BLOCKS elementary lengths. A ten-day block spans exactly n.
    start=BLOCKS*i
    k,j=divmod(start,n)
    first=min(BLOCKS,n-j)
    yield k,first
    if first!=BLOCKS:
        yield k+1,BLOCKS-first


def fields_check(atm,data):
    if set(atm)!={'temperatureK','vapourKgM2','capacityKgM2','pressurePa','blockWeight'}:
        raise ValueError('missing atmosphere')
    t,v,cap=[atm[name] for name in ('temperatureK','vapourKgM2','capacityKgM2')]
    p=atm['pressurePa']
    if (p.shape!=(N,) or not np.isfinite(p).all() or p.min()<=0 or
            not all(a.shape==(4,BLOCKS,N) and np.isfinite(a).all() and a.min()>=0 for a in (t,v,cap))
            or np.any(v>cap+1.e-10) or (cap<=0.).any() or (t<=0.).any() or
            not np.allclose(t.mean(1),data['temperature'][8:],rtol=1.e-12,atol=1.e-10)):
        raise ValueError('temperature or column stock outside physical support')
    simple=v.mean(1)[::2]/cap.mean(1)[::2]
    if not np.allclose(simple,data['saturation'][8::2],rtol=1.e-11,atol=1.e-11):
        raise ValueError('incompatible vapour or averaging window')


class Witness(Ledger):
    def attach(self,s,clock,g,driver):
        driver.flow.bind(clock,driver)
        active=super().attach(s,clock,g,driver)
        if self.n<BLOCKS:
            raise ValueError('insufficient temporal support')
        self.weight=np.zeros(4*BLOCKS,np.int32)
        self.atm={name:np.zeros((4*BLOCKS,N)) for name in
                  ('temperatureK','vapourKgM2','capacityKgM2')}
        return active

    def record(self,s):
        if self.last==self.clock.number:
            return
        super().record(s)
        if hasattr(self,'ticks'):
            self.ticks.observe(self.last)
        step=self.last-8*self.n-1
        if step<0:
            return
        quarter,j=divmod(step,self.n)
        t=observed_t(self.driver,quarter,j).ravel()
        if quarter%2:
            index=j if quarter==1 else self.n-j-1
            q=self.driver.cache[index][1][self.driver.lookup].ravel()
        else:
            q=self.driver.pivots[quarter][0].capacity.ravel()
        v=(s.vapor+s.upper).ravel()
        if not (v.min()>=0 and np.all(v<=q+1.e-10)):
            raise ValueError('observed tracer outside measured capacity')
        for k,m in span(step,self.n):
            self.weight[k]+=m
            self.atm['temperatureK'][k]+=m*t
            self.atm['vapourKgM2'][k]+=m*v
            self.atm['capacityKgM2'][k]+=m*q

    def finish(self,manifest,data,timeline):
        if (self.last!=12*self.n or self.clock.number!=self.last or self.driver.flow.tick!=self.last
                or not (self.weight==self.n).all()):
            raise ValueError('incomplete clock')
        atm={name:(v/self.n).reshape(4,BLOCKS,N) for name,v in self.atm.items()}
        atm.update(pressurePa=self.driver.reference.p.ravel(),blockWeight=self.weight)
        fields_check(atm,data)
        f=self.driver.flow
        counts=f.lift.faceSteps if f.lift else 0
        if counts!=len(f.up)*self.last:
            raise ValueError('missing slope evidence')
        manifest.update(measuredAtmosphere=content(atm),transport=dict(
            proof=f.proof.tolist(),units=['dry','low','throughCloudLevel','heightMoment','full'],
            balance=f.peak.tolist(),ascents=counts,disjoint=f.lift.reentry if f.lift else 0))
        version=self.driver.summary()['version']
        if version!=manifest['version']:
            raise ValueError('incompatible carrier')
        if version!=VERSION:
            from condensable import VERSION as LIMITED
            expected=getattr(self,'column_version',LIMITED)
            if (version!=expected or f.audit['attempts']!=counts or
                    f.audit['peakFraction']>1.+1.e-13 or manifest['flow']['faceBound']>1.+1.e-13):
                raise ValueError('profile support')
            manifest['saturationTransfer']=f.audit.copy()
        fields=dict(tick=self.tick,**self.fields)
        proof=dict(format=FORMAT,names=list(NAMES),version=version,source=fingerprint(manifest),
                   seed=manifest['seed'],mode=manifest['mode'],steps=self.n,
                   subnormal=self.subnormal,hash=content(fields))
        confirm_version(proof,fields,manifest,data,timeline,version,FORMAT)
        return fields,atm,proof
