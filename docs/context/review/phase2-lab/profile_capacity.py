"""Integral of the existing saturation ceiling above an arbitrary mass coordinate."""
from pathlib import Path
import sys
import json
import numpy as np
from ground import read_solid
from simulation import inputs,SHAPE,Planet
from transit import Transit
from layer_flow import HIGH,LOW
from thermo import G,specific
from proof4 import fingerprint


class Profile:
    def __init__(self,mass,q):
        # Cumulative air mass from the top, then q_sat in kg/kg at the same levels.
        if (mass.ndim!=2 or len(mass)<2 or q.shape!=mass.shape or
                not np.isfinite(mass+q).all() or (mass[0]!=0.).any() or
                (mass[-1]<=0.).any() or (np.diff(mass,axis=0)<0).any() or (q<0.).any()):
            raise ValueError('invalid column')
        self.mass,self.q=mass,q
        dm=np.diff(mass,axis=0)
        stock=.5*(q[1:]+q[:-1])*dm
        self.top=np.vstack([np.zeros((1,q.shape[1])),np.cumsum(stock,axis=0)])
        self.high=self.capacity(HIGH*mass[-1],np.arange(q.shape[1]))
        self.low=self.top[-1]-self.high

    @classmethod
    def from_thermal(cls,t,phase):
        lat=np.where(t.north,phase,1.-phase)
        k=np.arange(21)[:,None]
        raw=np.array([t.level(int(i),lat) for i in k.ravel()]).reshape(21,2,-1)
        z=t.z.ravel()
        idx=np.arange(len(z))
        d=z.astype(int)
        if z.min()<0 or z.max()>=20:
            raise ValueError('geopotential')
        def clip(v):
            bottom=v[d,idx]+(z-d)*(v[d+1,idx]-v[d,idx])
            return np.where(k<z,bottom,v)[::-1]
        p,temperature=[clip(raw[:,i]) for i in range(2)]
        return cls((p-p[:1])/G,specific(temperature,p))

    def capacity(self,m,source):
        if not (m.shape==source.shape and np.isfinite(m).all() and (m>=0).all() and
                np.all(m<=self.mass[-1,source]+1.e-8)):
            raise ValueError('outside source column')
        m=np.minimum(m,self.mass[-1,source])
        k=np.sum(self.mass[1:-1,source]<m,axis=0)
        left=self.mass[k,source]
        step=self.mass[k+1,source]-left
        f=np.divide(m-left,step,out=np.zeros_like(left),where=step>0)
        q0=self.q[k,source]
        return self.top[k,source]+(m-left)*(q0+.5*f*(self.q[k+1,source]-q0))

    def portions(self,source,available,recv_low):
        # Order the same dry parcels on both sides by pressure, including the two partial intervals.
        a=available
        b=np.minimum(a,HIGH*self.mass[-1,source])
        c=(1.-recv_low)*a
        x=self.capacity(a,source)
        y=self.capacity(b,source)
        z=self.capacity(c,source)
        hh=np.minimum(y,z)
        hl=np.maximum(0.,y-z)
        lh=np.maximum(0.,z-y)
        ll=x-np.maximum(y,z)
        if not (ll>=-1.e-12).all():
            raise ValueError('non-monotone capacity')
        return hh,hl,lh,np.maximum(0.,ll)


def tests():
    a=np.linspace(0,100,21)[:,None]
    q=np.array([[.001,.002,.001]])
    mass=np.tile(a,(1,3))
    air=Profile(mass,np.tile(q,(len(a),1)))
    i=np.arange(3)
    for v in np.arange(0.,101.):
        x=v*np.ones_like(i,dtype=float)
        assert np.allclose(air.capacity(x,i),v*q[0],rtol=0.,atol=1.e-15)
    for sign in (-1,1):
        col=Profile(mass,q+sign*.00001*mass)
        x=np.array([80.,1.,88.])
        assert np.allclose(col.capacity(x,i),x*(q[0]+sign*.000005*x))
        for low in (np.array([.125,0.,.05]),np.full_like(x,LOW)):
            hh,hl,lh,ll=col.portions(i,x,low)
            assert np.allclose(hh+hl+lh+ll,col.capacity(x,i))
            assert np.allclose(hh+lh,col.capacity(x*(1.-low),i))
    for bad in [mass[::-1],-mass,mass*np.nan]:
        try:
            Profile(bad,np.ones_like(mass))
        except ValueError:
            continue
        raise AssertionError('missing profile rejection')


def investigate(p,base,s):
    m,x=read_solid(base,s)
    d=Transit(p,x['z'].reshape(SHAPE),inputs(s)['wind'],r=2,segments=16)
    f=d.flow
    f.prepare(d.dt)
    a=f.lift
    i,j=f.src,f.dst
    result=[]
    for phase in (0.,1.):
        profile=Profile.from_thermal(d.thermal,phase)
        col,b,_,_=d.pivots[int(2*phase)]
        cap=col.capacity.ravel()
        assert np.allclose(profile.top[-1],cap,atol=1.e-10,rtol=0)
        assert np.allclose(profile.low,cap*b.ravel(),atol=1.e-10,rtol=0.)
        share,h,_=a.apply(a.interpolated(phase),np.ones_like(a.depth))
        accessible=a.above(h)
        hh,hl,lh,ll=profile.portions(i,accessible,np.full_like(h,LOW))
        take=(hh+hl+lh+ll)/accessible*f.f
        full=f.f*(share*profile.low[i]/f.alo[i]+(1.-share)*profile.high[i]/f.ahi[i])
        missing=np.maximum(0.,full-take)
        opposed=np.maximum(0.,take-full)
        k=int(np.argmax(missing))
        des=np.bincount(j,weights=missing,minlength=len(x['z']))
        assert np.allclose(share*a.above(h),np.maximum(0.,a.above(h)-f.ahi[i]),rtol=0.,atol=1.e-8)
        result.append(dict(phase=phase,rising=len(h),over=int((missing>1.e-10).sum()),
            reverse=int((opposed>1.e-10).sum()),availableKgM2Mean=float(take.sum()/len(cap)),
            layerKgM2Mean=float(full.sum()/len(cap)),lostKgM2Mean=float(missing.sum()/len(cap)),
            excessFraction=float(missing.sum()/full.sum()),peakCell=int(des.argmax()),
            peakExcessKgM2=float(des.max()),source=int(i[k]),recipient=int(j[k]),
            requested=float(full[k]),maximum=float(take[k]),heightM=float(a.depth[k]),
            accessibleM=float(h[k]),verticalClosures=int((share==0).sum())))
    return dict(seed=s,surface=fingerprint(m),flow=f.key,steps=d.n,records=result)


if __name__=='__main__':
    tests()
    p=Planet()
    print(json.dumps([investigate(p,Path(sys.argv[1]),int(s)) for s in sys.argv[2:]],indent=1))
