"""Dry-column conservative remapping at a common crest, on the two existing air layers."""
import numpy as np
from scipy import sparse
from sphere import Flow,N
from vertical import LOW
from pin import digest

HIGH=1-LOW


def lower_share(reachable,mass):
    """Fraction *of the accessible dry column* lying within its bottom pressure box."""
    if not (reachable.shape==mass.shape and np.isfinite(reachable+mass).all()
            and (reachable>0).all() and (reachable<=mass+1.e-8).all()):
        raise ValueError('incompatible dry mass')
    return np.clip(1.-HIGH*mass/reachable,0.,LOW)


class LayerFlow(Flow):
    def __init__(self,p,mass,flux,height,above):
        a=mass.ravel()
        if not (a.shape==(N,) and height.shape==a.shape and np.isfinite(a+height).all()
                and (a>0).all() and (height>=0).all() and flux.shape==p.i.shape
                and np.isfinite(flux).all() and np.max(np.abs(p.B@flux))<=1.e-11*max(abs(flux).max(),1.)):
            raise ValueError('unbalanced dry carrier')
        super().__init__(p,a,flux)
        self.limit*=HIGH
        self.mass=a
        self.alo=a*LOW
        self.ahi=a*HIGH
        src=np.where(flux>0,p.i,p.j)
        dst=np.where(flux>0,p.j,p.i)
        climb=(height[src]<height[dst])&(flux!=0)
        descend=(height[src]>height[dst])&(flux!=0)
        self.up=np.flatnonzero(climb)
        self.src,self.dst=src[climb],dst[climb]
        self.stream=abs(flux[climb])/p.area
        self.slopes=src,dst,abs(flux)/p.area,climb,descend
        # The receiver on a descent gets no credit for particles entering below the sill.
        received=np.full(len(src),LOW)
        received[descend]=lower_share(np.where(flux>0,above[1],above[0])[descend],a[dst[descend]])
        self.received=received
        flat=height[p.i]==height[p.j]
        if not all(np.allclose(v[flat],a[k[flat]],rtol=0.,atol=1.e-8)
                   for k,v in zip([p.i,p.j],above,strict=True)):
            raise ValueError('lost flat contact')
        self.key=digest(src,dst,flux,a,height,received)
        self.prepared=None

    def prepare(self,dt):
        if not 0<dt<=self.limit:
            raise ValueError('layer CFL')
        src,dst,rate,up,down=self.slopes
        f=rate*dt
        self.stay=1-dt*self.rate
        self.f=self.stream*dt
        give=(LOW-self.received[down])*f[down]
        self.sink=np.bincount(dst[down],give,minlength=N)
        def mat(sel,w):
            return sparse.csr_matrix((w,(dst[sel],src[sel])),shape=(N,N))
        # Non-climbing contributions only. For a climb the bottom share is time-dependent.
        self.below=mat(~up,self.received[~up]*f[~up]/self.alo[src[~up]])
        self.above=mat(down,give/self.alo[src[down]])
        self.prepared=dt

    def remap(self,lo,hi,share,dt):
        if self.prepared!=dt:
            self.prepare(dt)
        if (share.shape!=self.f.shape or not np.isfinite(share).all() or
                (share<0).any() or (share>LOW).any() or lo.shape!=hi.shape or lo.size!=N):
            raise ValueError('invalid moving part')
        i,j=self.src,self.dst
        low,high=lo.ravel(),hi.ravel()
        # On an upslope the last fraction of the incoming lower parcel can only come from above.
        deficit=(LOW-share)*self.f
        retain=np.bincount(i,deficit,minlength=N)
        incoming=(self.f*share)*(low[i]/self.alo[i])+deficit*(high[i]/self.ahi[i])
        stayHi=self.stay-retain/self.ahi
        if stayHi.min() < -1.e-14:
            raise ArithmeticError('overdraw')
        x=(self.stay+retain/self.alo)*low+self.below@low+np.bincount(j,incoming,minlength=N)
        y=np.maximum(stayHi,0.)*high+dt*(self.mat@high)+self.above@low
        # Local dry mass restoration from the *post-transport* volume, with its own tracer.
        residual=retain-self.sink
        positive=np.maximum(residual,0)
        negative=np.maximum(-residual,0)
        z=x*(positive/(self.alo+positive))-y*(negative/(self.ahi+negative))
        return (x-z).reshape(lo.shape),(y+z).reshape(hi.shape)

    def direct(self,lo,hi,share,dt):
        """Slow independent reference. Follow each of the four face paths explicitly."""
        src,dst,rate,up,down=self.slopes
        ld=np.full(len(src),LOW)
        ld[up]=share
        lr=self.received
        f=rate*dt
        def put(index,q):
            return np.bincount(index,q,minlength=N)
        lm=put(dst,lr*f)-put(src,ld*f)
        hm=put(dst,(1.-lr)*f)-put(src,(1.-ld)*f)
        assert np.max(np.abs(lm+hm)/self.mass)<1.e-12
        assert np.all(put(src,ld*f)<=self.alo+1.e-10) and np.all(put(src,(1.-ld)*f)<=self.ahi+1.e-10)
        a,b=lo.ravel()/self.alo,hi.ravel()/self.ahi
        ll,hl=np.minimum(ld,lr)*f,np.maximum(0.,lr-ld)*f
        lh,hh=np.maximum(0.,ld-lr)*f,(1-np.maximum(ld,lr))*f
        assert np.allclose(ll+hl+lh+hh,f,rtol=1.e-14,atol=1.e-11)
        low=lo.ravel()-put(src,(ll+lh)*a[src])+put(dst,ll*a[src]+hl*b[src])
        high=hi.ravel()-put(src,(hh+hl)*b[src])+put(dst,hh*b[src]+lh*a[src])
        z=np.where(lm>=0,lm*low/(self.alo+lm),lm*high/(self.ahi+hm))
        return (low-z).reshape(lo.shape),(high+z).reshape(hi.shape)
