"""Available ascent from measured carrier speed, humidity and hydrostatic slope."""
import numpy as np
from barrier_air import limits
from convective import CP
from thermo import G,specific
from layer_flow import lower_share,LOW


def reach(dry,wet,depth,energy,lcl):
    # dry, wet are effective N² in s^-2; energy is U² (twice the normal kinetic energy).
    if not (np.isfinite(dry+wet+depth+energy+lcl).all() and (depth>0).all() and (dry>=0).all()
            and (wet>=0).all() and (energy>=0).all() and (lcl>=0).all() and (lcl<=depth).all()):
        raise ValueError('invalid lift')
    first=np.sqrt(np.divide(energy,dry,out=np.full_like(depth,np.inf),where=dry>0))
    left=np.maximum(0.,energy-dry*lcl*lcl)
    grad=dry*lcl
    denom=grad+np.sqrt(grad**2+wet*left)
    # A marginally unforced column does not carry any material at zero flux.
    extra=np.divide(left,denom,out=depth.copy(),where=denom>0)
    return np.where(energy==0,0.,np.minimum(depth,np.where(first<=lcl,first,lcl+extra)))


def work(dry,wet,h,lcl):
    delta=np.maximum(0.,h-lcl)
    return dry*(h-delta)*(h+delta)+wet*delta**2


def evaluate(y,idx,z):
    k=np.floor(z).astype(int)
    return y[k,idx]+(z-k)*(y[k+1,idx]-y[k,idx])


class Ascent:
    def __init__(self,thermal,idx,crest,speed,mass):
        self.thermal,self.idx,self.crest=thermal,idx,crest
        self.base=thermal.z.ravel()[idx]
        self.depth=1000.*(crest-self.base)
        if not (len(idx)>0 and (self.depth>0.).all() and (speed>0).all() and
                np.isfinite(self.depth+speed).all() and np.all(crest<20)):
            raise ValueError('empty or invalid slope')
        self.speed,self.energy=speed,speed**2
        self.mass=mass[idx]
        self.pressure=np.stack([thermal.level(k,.5)[0].ravel() for k in range(21)])
        self.ground=evaluate(self.pressure,idx,self.base)
        self.top=self.pressure[-1,idx]
        assert np.allclose((self.ground-self.top)/G,self.mass,rtol=0.,atol=1.e-8)
        self.lowest=lower_share(self.above(0.),self.mass)

    def above(self,h):
        return (evaluate(self.pressure,self.idx,np.maximum(self.base,self.crest-h*.001))-self.top)/G

    def layer(self,h):
        return np.where(h>=self.depth,LOW,lower_share(self.above(h),self.mass))

    def solve(self,phase,r):
        cols=limits(self.thermal,phase,self.idx,self.crest,self.base,self.speed,r)
        dry,wet=[cols[k][1]/self.depth**2 for k in ('dry','moist')]
        phase_grid=np.where(self.thermal.north,phase,1.-phase)
        temp=np.stack([self.thermal.level(k,phase_grid)[1].ravel()
                       for k in range(2+int(self.crest.max()))])
        t=evaluate(temp,self.idx,self.base)
        return dry,wet,t,cols

    def dry_adiabat(self,temp,lift):
        p=evaluate(self.pressure,self.idx,self.base+.001*lift)
        return np.log(specific(temp-G*lift/CP,p)/specific(temp,self.ground))

    def parameter(self,phase,r):
        dry,wet,t,_=self.solve(phase,r)
        # Work only to the dry stopping height. A drier parcel cannot reach its LCL.
        critical=reach(dry,wet,self.depth,self.energy,self.depth)
        log_drop=self.dry_adiabat(t,critical)
        # Insignificant slopes may be below one ulp in the humidity profile.
        if (log_drop[critical>1.e-7]>=0.).any():
            raise ValueError('non-decreasing saturation on dry ascent')
        return dry,wet,np.divide(critical,-log_drop,out=np.zeros_like(critical),where=log_drop<0)

    def precompute(self,r,segments):
        if type(r)!=int or r<1 or type(segments)!=int or segments<1:
            raise ValueError('bad resolution')
        self.cache=np.stack([self.parameter(k/segments,r) for k in range(segments+1)])
        self.segments=segments

    def interpolated(self,w):
        if not 0<=w<=1:
            raise ValueError('outside atmosphere')
        key=w*self.segments
        j=int(key)
        frac=key-j
        if frac==0:
            return self.cache[j]
        return self.cache[j]+frac*(self.cache[j+1]-self.cache[j])

    def exact_lcl(self,t,critical,rh):
        goal=np.log(np.maximum(np.finfo(float).tiny,rh))
        a=np.zeros_like(critical)
        b=critical.copy()
        for _ in range(30):
            mid=(a+b)*.5
            blocked=self.dry_adiabat(t,mid)>goal
            a=np.where(blocked,mid,a)
            b=np.where(blocked,b,mid)
        return np.where(rh==1.,0.,np.where(self.dry_adiabat(t,critical)>goal,critical,b))

    def apply(self,pars,rh,*,exact=None):
        if not (rh.shape==self.depth.shape and np.isfinite(rh).all() and
                (rh>=0).all() and (rh<=1.+1.e-12).all()):
            raise ValueError('invalid humidity')
        dry,wet,scale=pars
        critical=reach(dry,wet,self.depth,self.energy,self.depth)
        q=np.minimum(1.,rh)
        if exact is None:
            lcl=np.minimum(critical,-np.log(np.maximum(q,np.finfo(float).tiny))*scale)
            # If dry support ends before saturation, all remaining work must be dry.
            lcl=np.where(lcl>=critical,self.depth,lcl)
        else:
            lcl=self.exact_lcl(exact,critical,q)
            lcl=np.where(lcl>=critical,self.depth,lcl)
        h=reach(dry,wet,self.depth,self.energy,lcl)
        return self.layer(h),h,np.minimum(lcl,critical)
