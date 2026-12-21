"""Rollback from a committed seasonal transition. Vary only the imposed temperature path."""
from pathlib import Path
from dataclasses import fields
from types import SimpleNamespace
import copy
import sys
import json
import numpy as np

from settings import ROOTS
from proof4 import read, unpack, load, fingerprint, reject
from simulation import (State, Planet, Clock, signature, atmosphere, grid, Basins,
                        KGM, inputs, KM, N, SHAPE, DAY, digest, integrate, check_budget, profiles)
from vertical import LOW
from thermo import Column, CE, G, specific, PROFILES, ZERO
from convective import onset
from exchange4 import HEAVY


class Thermal:
    """Same AFGL column, fixed air mass and linear temperature trajectory."""
    def __init__(self,p,z,speed):
        self.z=np.maximum(z,0)*KM
        lat=abs(p.lat.reshape(SHAPE))*180/np.pi
        self.north=p.lat.reshape(SHAPE)>=0
        self.m=np.clip((lat-15)/30,0,1)
        self.h=np.clip((lat-45)/15,0,1)
        self.speed=speed

    def level(self,k,summer):
        def mix(key,s):
            def curve(prefix):
                return s*PROFILES[prefix+'s'][key][k]+(1-s)*PROFILES[prefix+'w'][key][k]
            return (1-self.m)*PROFILES['t'][key][k]+(self.m-self.h)*curve('m')+self.h*curve('s')
        return 100*mix('hPa',.5),mix('K',summer)

    def column(self,season,dt):
        if not (0<=season<=1 and 0<dt<np.inf):
            raise ValueError('invalid forcing')
        k=np.where(self.north,season,1-season)
        levels=[self.level(j,k) for j in range(21)]
        z=self.z
        h=np.arange(5)[:,None,None]+z[None,:,:]
        if h.max()>=20:
            raise ValueError('AFGL support exhausted')
        base=np.floor(h).astype(int)
        frac=h-base
        idx=np.indices(z.shape)
        def sample(profiles):
            a=profiles[base,*idx]
            return a+frac*(profiles[base+1,*idx]-a)
        air,temperatures=map(np.stack,zip(*levels,strict=True))
        pressure=sample(air)
        values=sample(temperatures)
        m=(pressure[0]-levels[-1][0])/G
        edge=pressure[0]-LOW*m*G
        cap=np.zeros_like(z)
        lower=np.zeros_like(z)
        for j in range(20):
            p,t=levels[j]
            pt,top=levels[j+1]
            f=np.clip(z-j,0,1)
            pl=p+f*(pt-p)
            dp=np.maximum(pl-np.maximum(pt,edge),0)
            rel=np.divide(dp,pl-pt,out=np.zeros_like(dp),where=pl>pt)
            q0,q1=specific(t+f*(top-t),pl),specific(top,pt)
            cap+=(pl-pt)*(q0+q1)/(2*G)
            lower+=dp*(q0+.5*rel*(q1-q0))/G
        c=Column.__new__(Column)
        c.p,c.t,c.speed,c.capacity=pressure[0],values[0],self.speed,cap
        c.exchange=c.p/(287.05*c.t)*CE*c.speed
        c.potential=c.exchange*specific(c.t,c.p)
        parts=[]
        for j in range(1,5):
            top=SimpleNamespace(t=values[j],p=pressure[j])
            w=(pressure[j-1]-pressure[j])/(pressure[0]-pressure[-1])
            parts.append((w,*onset(c,top,m*LOW,j*1000.,dt)))
        assert np.all((cap>lower)&(lower>0)) and np.all(m>0)
        return c,lower/cap,parts,m*LOW


def fixture(p,z,inp):
    flow,c,b,stats,n=atmosphere(p,z,inp['wind'])
    a,parts=profiles(p,z,c,n,(1,2,3,4))
    model=Thermal(p,z,c[0].speed)
    dt=90*DAY/n
    pivots=[]
    for j,k in enumerate((0,.5,1,.5)):
        col,l,f,m=model.column(k,dt)
        for key in ('t','p','speed','capacity','exchange','potential'):
            assert np.allclose(getattr(col,key),getattr(c[j],key),rtol=1e-12,atol=1e-10),key
        assert np.allclose(l,b[j],rtol=1e-12,atol=1e-12)
        assert np.allclose(m,a,rtol=1e-12)
        assert np.allclose(np.array(f),np.array(parts[j]),rtol=1.e-12,atol=1e-11)
        # Exact control knots. Interpolated knots are calculated at fixed pressure.
        pivots.append((c[j],b[j],parts[j],a))
    reject(model.column,np.nan,dt)
    reject(model.column,2.,dt)
    return flow,n,model,pivots


def restore(g,n,snap,idx,expected):
    clock=Clock(SHAPE)
    state=State(**{f.name:snap[f.name].copy() for f in fields(State)})
    g.active=snap['active'].copy()
    clock.number=int(snap['number'])
    clock.open=list(snap['continuing'].copy())
    clock.run=list(snap['elapsed'].copy())
    if not (clock.number==idx*n and signature(state,g,clock)==expected):
        raise ValueError('foreign or damaged snapshot')
    return state,clock


def window(p,z,geometry,flow,m,obs,record,idx,forcing,ramp,horizon=16):
    n=m['steps']
    total=m['W']['equivalentDepth']*KGM*N
    g=grid(p,z,flow,(z<=0).astype(float))
    basin=Basins(p,z,g.down,g.wet)
    state,clock=restore(g,n,geometry,idx,m['seasons'][idx]['start'])
    state.check(total)
    save=state.stocks()
    previous=forcing[0][0]
    change=[]
    for j in range(horizon):
        k=0 if ramp==0 else min(16,(j+1)*16//ramp)
        c,l,f,mass=forcing[k]
        excess=np.maximum(0,state.vapor+state.upper-c.capacity)
        before=state.stocks()
        o,worst=integrate(state,g,c,l,n,basin,f,mass,clock,steps=1)
        b=check_budget(before,state,o,total)
        rain=o['maxRate']
        if ramp==1 and j==0:
            assert np.array_equal(np.packbits(rain>=HEAVY),record[idx*n,:N//8])
        change.append(dict(step=j+1,peak=float(rain.max()),count=int((rain>=HEAVY).sum()),
            starts=int(o['rain_onsets'].sum()),capacityLoss=float(np.maximum(0,previous.capacity-c.capacity).mean()),
            preTransportSurplus=float(excess.mean()),condense=float(o['condensation'].mean()),
            rain=float(o['rain'].mean()),snowfall=float(o['snowfall'].mean()),maxCFL=m['flow']['maxCFL'],
            worst=worst/total,absChannel=max(map(abs,b['balances'].values()))))
        previous=c
    assert np.isclose(sum(save.values()),sum(state.stocks().values()),rtol=1e-9)
    assert max(r['worst'] for r in change)<=1e-9
    return dict(ramp=ramp,peak=max(r['peak'] for r in change),starts=sum(r['starts'] for r in change),
        rain=sum(r['rain'] for r in change),excess=sum(r['preTransportSurplus'] for r in change),
        end=signature(state,g,clock),trace=change)


def run(p,y,seed):
    m,x,o=load(p,y,seed)
    assert read(y/'repeat'/f'{seed}.json')==m
    z=x['z'].reshape(SHAPE)
    flow,n,model,pivots=fixture(p,z,inputs(seed))
    assert n==m['steps']
    bits=unpack(y/'joint'/f'{seed}-weather.npz')['events']
    cases=[]
    for idx in (1,3):
        file=y/'repeat'/f'{seed}-before-{idx}.npz'
        snap=unpack(file)
        bad=snap['vapor'].copy()
        bad.flat[0]=np.nextafter(bad.flat[0],np.inf)
        reject(restore,SimpleNamespace(),n,dict(snap,vapor=bad),idx,m['seasons'][idx]['start'])
        start=(0.,.5,1.,.5)[idx-1]
        forcing=[pivots[idx-1]]+[model.column(start+(.5-start)*k/16,90*DAY/n)
                                    for k in range(1,16)]+[pivots[idx]]
        sample=lambda ramp:window(p,z,snap,flow,m,o,bits,idx,forcing,ramp)
        trials=[sample(ramp) for ramp in (0,1,2,4,8,16)]
        assert trials[1]==sample(1)
        cases.append(dict(start=m['seasons'][idx]['start'],index=idx,results=trials))
    return dict(seed=seed,identity=fingerprint(m),hoursPerStep=90*24/n,spans=cases,
                restored=True,knots=True,corruptRejected=True)


if __name__=='__main__':
    y=Path(sys.argv[1])
    p=Planet()
    print(json.dumps([run(p,y,int(s)) for s in sys.argv[2:]],allow_nan=False,indent=1))
