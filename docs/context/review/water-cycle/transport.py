"""Finite-volume water equivalent per unit area, on equal square cells."""
import hashlib
import numpy as np


def digest(*fields):
    h = hashlib.sha256()
    for a in fields:
        x = np.asarray(a,dtype='<f8')
        h.update(np.asarray(x.shape,dtype='<i8').tobytes())
        h.update(x.tobytes())
    return h.hexdigest()


class Flow:
    """Face-normal velocities in length/time. No inflow from outside."""
    def __init__(self, x, y, dx=1., boundary='closed'):
        x,y=np.asarray(x,float).copy(),np.asarray(y,float).copy()
        h,w=x.shape[0],x.shape[1]-1
        if not (dx>0 and np.isfinite(dx) and h>0 and w>0 and y.shape==(h+1,w)
                and np.isfinite(x).all() and np.isfinite(y).all()):
            raise ValueError('grid')
        if boundary=='closed':
            x[:,[0,-1]]=0
            y[[0,-1]]=0
        elif boundary=='periodic':
            if not (np.array_equal(x[:,0],x[:,-1]) and np.array_equal(y[0],y[-1])):
                raise ValueError('mismatched seam')
        elif boundary!='open':
            raise ValueError('boundary')
        self.shape=(h,w)
        self.dx=dx
        self.open=boundary=='open'
        self.periodic=boundary=='periodic'
        self.speed=(np.maximum(x[:,1:],0), np.maximum(-x[:,:-1],0),
                    np.maximum(y[1:],0),np.maximum(-y[:-1],0))
        self.rate=sum(self.speed)/dx
        self.limit=1/self.rate.max() if self.rate.max() else np.inf

    @classmethod
    def centered(cls,u,v,dx,boundary='closed'):
        x=np.pad(u,((0,0),(1,1)),mode='wrap' if boundary=='periodic' else 'edge')
        y=np.pad(v,((1,1),(0,0)),mode='wrap' if boundary=='periodic' else 'edge')
        return cls((x[:,1:]+x[:,:-1])/2,(y[1:]+y[:-1])/2,dx,boundary)

    def advance(self,q,dt,backward=False):
        if not (0<dt<=self.limit and np.isfinite(dt)):
            raise ValueError('CFL')
        if q.shape!=self.shape or not np.isfinite(q).all() or q.min()<0:
            raise ValueError('invalid Q')
        # A face's single positive donor flux is read once by its receiver.
        flux=[None]*4
        for i in (range(3,-1,-1) if backward else range(4)):
            flux[i]=q*(self.speed[i]*(dt/self.dx))
        east,west,south,north=flux
        # stay is the donor remainder, computed from the sum of exit rates.
        stay=1-dt*self.rate
        if stay.min() < -1e-14:
            raise ArithmeticError('negative retention')
        out=q*np.maximum(0,stay)
        out[:,1:]+=east[:,:-1]
        out[:,:-1]+=west[:,1:]
        out[1:]+=south[:-1]
        out[:-1]+=north[1:]
        if self.periodic:
            out[:,0]+=east[:,-1]
            out[:,-1]+=west[:,0]
            out[0]+=south[-1]
            out[-1]+=north[0]
        loss=0.
        if self.open:
            loss=(east[:,-1].sum()+west[:,0].sum()+south[-1].sum()+north[0].sum())*self.dx**2
        return out,loss
