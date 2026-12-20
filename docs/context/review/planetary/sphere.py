"""Two concentric equal-area square charts, joined along the entire great circle."""
import numpy as np
from scipy import sparse
from scipy.sparse.linalg import factorized
from scipy.sparse.csgraph import connected_components
from pin import DX,SHAPE
from transport import digest

N=32768
R=DX*np.sqrt(N/(4*np.pi))


def xyz(x,y):
    # Local x points east on both charts. Coordinates are center indices.
    x,y=np.broadcast_arrays(np.asarray(x,float),np.asarray(y,float))
    side=np.where(x<127.5,1.,-1.)
    a=(np.where(side>0,x,255-x)-63.5)/64
    b=(63.5-y)/64
    r=np.maximum(abs(a),abs(b))
    if r.max()>1+1e-12:
        raise ValueError('chart')
    u=np.divide(a,r,out=np.zeros_like(r),where=r>0)
    v=np.divide(b,r,out=np.zeros_like(r),where=r>0)
    X=np.where(abs(a)>=abs(b),np.sign(a)*np.cos(np.pi*v/4),np.sin(np.pi*u/4))
    Y=np.where(abs(b)>=abs(a),np.sign(b)*np.cos(np.pi*u/4),np.sin(np.pi*v/4))
    scale=r*np.sqrt(2-r*r)
    return np.stack((side*(1-r*r),scale*X,scale*Y),axis=-1)


def arc(p,q):
    return 2*np.arcsin(np.minimum(1,np.linalg.norm(p-q,axis=-1)/2))*R


def dot(p,q):
    return (p*q).sum(axis=-1)


def transport(p,q,v):
    # Levi-Civita transport along shortest great circle. No antipodal faces.
    return v-(p+q)*(dot(v,q)/(1+dot(p,q)))[...,None]


class Planet:
    def __init__(self,sub=4):
        ids=np.arange(N)
        y,x=np.divmod(ids,256)
        self.area=DX**2
        self.xyz=xyz(x,y)
        assert np.allclose(dot(self.xyz,self.xyz),1,rtol=0,atol=2e-15)
        self.lat=np.arcsin(self.xyz[:,2])
        east=np.cross([0,0,1.],self.xyz)
        self.east=east/np.linalg.norm(east,axis=1)[:,None]
        self.south=np.cross(self.east,self.xyz)
        # E,W,S,N. Corners have two distinct faces between the same cells.
        dy=np.array([0,0,1,-1])
        dx=np.array([1,-1,0,0])
        xx=x[:,None]+dx
        yy=y[:,None]+dy
        seam=(xx//128!=x[:,None]//128)|(yy<0)|(yy>=128)
        n=np.where(seam,(y*256+255-x)[:,None],yy*256+xx)
        self.neighbors=n
        i,d=np.nonzero(ids[:,None]<n)
        j=n[i,d]
        self.i,self.j,self.seam=i,j,seam[i,d]
        assert len(i)==2*N and self.seam.sum()==512
        assert np.all((n[j]==i[:,None]).any(axis=1))
        self.distance=arc(self.xyz[i],self.xyz[j])
        def point(t):
            return xyz(x[i]+dx[d]/2+dy[d]*t,y[i]+dy[d]/2-dx[d]*t)
        self.mid=point(0)
        self.length=np.zeros_like(self.distance)
        # Integrate metric length and the co-normal along each curved face.
        self.normal=np.zeros_like(self.mid)
        prev=point(-.5)
        for k in range(sub):
            nxt=point((k+1)/sub-.5)
            dl=arc(prev,nxt)
            m=point((k+.5)/sub-.5)
            axis=np.cross(prev,nxt)
            normal=axis/np.linalg.norm(axis,axis=1)[:,None]
            self.normal+=transport(m,self.mid,normal)*dl[:,None]
            self.length+=dl
            prev=nxt
        self.normal*=np.sign(dot(self.normal,self.xyz[j]-self.xyz[i]))[:,None]
        assert np.all(self.length>0) and np.all(dot(self.normal,self.xyz[j]-self.xyz[i])>0)
        self.hash=digest(self.xyz,i,j,self.length,self.distance,self.normal,self.area)
        self.B=sparse.csr_matrix((np.repeat([1.,-1.],len(i)),
            (np.r_[i,j],np.tile(np.arange(len(i)),2))),shape=(N,len(i)))
        assert connected_components(self.B@self.B.T,directed=False)[0]==1
        self.w=self.length/self.distance

    def project(self,a,wind):
        i,j=self.i,self.j
        vec=wind*a.reshape(-1,1)
        raw=.5*dot(self.normal,transport(self.xyz[i],self.mid,vec[i])+
                                transport(self.xyz[j],self.mid,vec[j]))
        if not hasattr(self,'solve'):
            L=self.B@sparse.diags(self.w)@self.B.T
            self.solve=factorized(L[1:,1:].tocsc())
        q=raw.copy()
        for _ in range(2):
            phi=np.r_[0.,self.solve((self.B@q)[1:])]
            q-=self.w*(phi[i]-phi[j])
        scale=max(1.,abs(raw).max())
        err=float(abs(self.B@q).max()/scale)
        assert err<1e-11
        return q,dict(divergence=err,flux=digest(q),grossSeam=float(abs(q[self.seam]).sum()),
            correction=float(np.linalg.norm((q-raw)/np.sqrt(self.w))),
            retained=float(np.linalg.norm(q/np.sqrt(self.w))))

    def drainage(self,z):
        land=np.maximum(z.ravel(),0)
        delta=land[:,None]-land[self.neighbors]
        dist=arc(self.xyz[:,None],self.xyz[self.neighbors])
        k=np.arange(N),np.argmax(delta/dist,axis=1)
        down=np.where(delta[k]>0,self.neighbors[k],-1)
        return down.reshape(SHAPE),dist[k][down>=0]


class Flow:
    def __init__(self,planet,a,q):
        donor=np.where(q>0,planet.i,planet.j)
        recv=np.where(q>0,planet.j,planet.i)
        coeff=abs(q)/(planet.area*a.ravel()[donor])
        self.rate=np.bincount(donor,coeff,minlength=N)
        self.limit=1/self.rate.max() if self.rate.max() else np.inf
        self.mat=sparse.csr_matrix((coeff,(recv,donor)),shape=(N,N))
        self.dt=None

    def advance(self,u,dt):
        if dt!=self.dt:
            if not 0<dt<=self.limit:
                raise ValueError('CFL')
            self.op=self.mat*dt+sparse.diags(np.maximum(0,1-dt*self.rate))
            self.dt=dt
        return (self.op@u.ravel()).reshape(u.shape),0.
