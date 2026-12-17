"""Finite-volume tests of two carrier closures. No game imports or mutations."""
import sys
from pathlib import Path
import numpy as np
from scipy import fft
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/'water-cycle'))
from transport import Flow,digest
from thermo import Column,PROFILES,G,CE,DAY,ZERO,specific


def moving(flow,a,q,dt,sat):
    """Single isobaric step. A changes the depth of a slab, not its density."""
    if (a<=0).any() or (sat<=0).any() or not np.isfinite(sat).all():
        raise ValueError('carrier or capacity')
    b,ea=flow.advance(a,dt)
    moved,eq=flow.advance(q,dt)
    if (b<=0).any():
        raise ValueError('empty carrier')
    rain=np.maximum(moved-b*sat,0)
    return b,moved-rain,rain,ea,eq


def divergence(x,y):
    return np.diff(x,axis=1)+np.diff(y,axis=0)


def project(a,u,v,dx,wrap=False):
    """Nearest solenoidal face mass transport. Homogeneous Neumann or X cylinder."""
    if not (a.shape==u.shape==v.shape and np.isfinite(a).all() and (a>0).all()):
        raise ValueError('reference mass')
    h,w=a.shape
    x=np.zeros((h,w+1))
    y=np.zeros((h+1,w))
    fx,fy=a*u,a*v
    x[:,1:-1]=(fx[:,1:]+fx[:,:-1])/2
    y[1:-1]=(fy[1:]+fy[:-1])/2
    if wrap:
        x[:,0]=x[:,-1]=(fx[:,0]+fx[:,-1])/2
    rawx,rawy=x.copy(),y.copy()
    # Graph Laplacian B Bᵀ. Each independent interior edge occurs exactly once.
    def eig(n,k=1):
        return 4*np.sin(np.pi*k*np.arange(n)/(2*n))**2
    lam=eig(h)[:,None]+eig(w,2 if wrap else 1)
    lam[0,0]=1
    fwd,back=(fft.fft,fft.ifft) if wrap else (fft.dct,fft.idct)
    # One residual solve restores local precision lost to cancellation
    # when differencing long-wave potentials on the 256-column grid.
    for _ in range(2):
        rhs=divergence(x,y)
        modes=fwd(fft.dct(rhs,axis=0,norm='ortho'),axis=1,norm='ortho')
        modes[0,0]=0
        phi=fft.idct(back(modes/lam,axis=1,norm='ortho').real,axis=0,norm='ortho')
        x[:,1:-1]+=np.diff(phi,axis=1)
        y[1:-1]+=np.diff(phi,axis=0)
        if wrap:
            x[:,0]+=phi[:,0]-phi[:,-1]
            x[:,-1]=x[:,0]
    assert not y[[0,-1]].any() and np.array_equal(x[:,0],x[:,-1])
    if not wrap:
        assert not x[:,0].any()
    # Flow stores outgoing donor speeds. Dividing by donor A transports
    # F times the donor mixing ratio, with the same CFL for air and vapor.
    f=Flow(x,y,dx,'periodic' if wrap else 'closed')
    f.speed=tuple(s/a for s in f.speed)
    f.rate=sum(f.speed)/dx
    f.limit=1/f.rate.max() if f.rate.max() else np.inf
    def norm(x,y):
        return float(np.sqrt((x[:,1:]**2).sum()+(y[1:]**2).sum()))
    raw=norm(rawx,rawy)
    corr=norm(x-rawx,y-rawy)
    final=norm(x,y)
    assert abs(raw**2-final**2-corr**2)<=1e-10*max(1,raw**2)
    error=float(np.max(abs(divergence(x,y)))/max(1,rawx.max(),rawy.max(),abs(rawx).max(),abs(rawy).max()))
    if error>1e-10:
        raise ArithmeticError('face divergence')
    return f,dict(wrap=wrap,rawNorm=raw,correction=corr,retained=final,
        relativeDivergence=error,blockedNormalL1=float(abs(fy[[0,-1]]).sum()+
        (0 if wrap else abs(fx[:,[0,-1]]).sum())),fluxHash=digest(x,y))


def columns(z,thermal,speed):
    """Temperature from D. Fixed hydrostatic reference p(z) from the four seasons."""
    north=np.arange(z.shape[0])[:,None]<=thermal[:,0].argmax()
    c=[Column(z,thermal,np.where(north,k,1-k),speed) for k in (0.,.5,1.,.5)]
    lat=90*(1-thermal)**(1/1.18)
    m=np.clip((lat-15)/30,0,1)
    h=np.clip((lat-45)/15,0,1)
    def level(j):
        def mix(key,s):
            def at(k):
                return PROFILES[k][key][j]
            def band(k):
                return s*at(k+'s')+(1-s)*at(k+'w')
            return (1-m)*at('t')+(m-h)*band('m')+h*band('s')
        return 100*mix('hPa',.5),[mix('K',np.where(north,k,1-k)) for k in (0.,.5,1.,.5)]
    p,t=level(0)
    surface=np.zeros_like(z)
    caps=[np.zeros_like(z) for _ in c]
    for j in range(20):
        pt,top=level(j+1)
        f=np.clip(z-j,0,1)
        pl=p+f*(pt-p)
        surface=np.where(z>=j,pl,surface)
        for k in range(4):
            low=t[k]+f*(top[k]-t[k])
            caps[k]+=(pl-pt)*(specific(low,pl)+specific(top[k],pt))/(2*G)
        p,t=pt,top
    a=(surface-p)/G
    assert (a>0).all() and np.allclose(surface,sum(col.p for col in c)/4)
    for col,cap in zip(c,caps):
        col.p=surface
        col.capacity=cap
        col.exchange=surface/(287.05*col.t)*CE*speed
        col.potential=col.exchange*specific(col.t,surface)
        assert np.isfinite(cap).all() and (cap>0).all() and (cap<a).all()
    return a,c


def cold(p,demand):
    """Only evaluate the old annual diagnostic where liquid demand exists."""
    if not (p.shape==demand.shape and np.isfinite(p).all() and np.isfinite(demand).all()
            and (p>=0).all() and (demand>=0).all()):
        raise ValueError('annual input')
    valid=demand>0
    return np.divide(p,p+demand,out=np.full(p.shape,np.nan),where=valid),valid
