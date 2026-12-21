"""Inherited 8x8 height reconstruction on demand. No reads from an image or viewport."""
import numpy as np
from scipy.sparse.csgraph import connected_components
from scipy.sparse import csr_matrix
from settings import HERE
from tiles import digest, N
from sphere import xyz, arc


def interpolate(p,z,idx):
    # Same operation order as Atlas-2 region.refine, restricted to requested parents.
    c=z[idx]
    d=z[p.neighbors[idx]]-c[:,None]
    x,y=np.meshgrid((np.arange(8)-3.5)/8,(np.arange(8)-3.5)/8)
    shift=((.5*(d[:,0]-d[:,1]))[:,None,None]*x+(.5*(d[:,2]-d[:,3]))[:,None,None]*y)
    bound=np.minimum(np.minimum(-d.min(1),d.max(1)),abs(c)*(1-4*np.finfo(float).eps))
    ratio=np.maximum(0,np.minimum(1,bound/np.maximum(np.abs(shift).max((1,2)),1e-300)))
    fine=c[:,None,None]+shift*ratio[:,None,None]
    if not (np.isfinite(fine).all() and np.allclose(fine.mean((1,2)),c,rtol=1.e-14,atol=1.e-16)
            and np.all((fine>0)==(c[:,None,None]>0))):
        raise ValueError('incompatible area, sign or missing interpolation')
    return fine


def adjacent(p,tokens):
    # Independent orientation rule. A corner has four faces (not always four unique neighbors).
    parent,pos=np.divmod(tokens,64)
    y,x=np.divmod(pos,8)
    res=tokens[:,None]+np.array([1,-1,8,-8])
    for j,mask in enumerate((x==7,x==0,y==7,y==0)):
        v=parent[mask]
        w=p.neighbors[v,j]
        border=np.where(w//256==v//256,7-x[mask]+8*y[mask],x[mask]+(0 if j==2 else 56))
        res[mask,j]=w*64+(y[mask]*8+7*j if j<2 else border)
    return res


class Sampling:
    def __init__(self,p,x,t):
        self.p=p
        ids=np.unique(np.r_[x['fineIds'],np.flatnonzero((t.body>=0)&(t.sizes[t.body]>0)&
                                  (t.sizes[t.body]<self.limit()))])
        self.rank=np.full(N,-1,dtype=np.int32)
        self.rank[ids]=np.arange(len(ids))
        self.parents=ids
        self.values=interpolate(p,x['z'],ids)
        assert np.array_equal(self.values[self.rank[x['fineIds']]],x['fineZ'])
        assert np.array_equal(interpolate(p,x['z'],ids[::-1])[::-1],self.values)
        self.ids=np.flatnonzero(np.isin(ids,x['fineIds'],invert=True))

    @staticmethod
    def limit():
        from tiles import LIMIT
        return LIMIT

    def get(self,tokens):
        ids,k=np.divmod(tokens,64)
        if np.any((ids<0)|(ids>=N)) or np.any(self.rank[ids]<0):
            raise ValueError('unsupported refinement')
        return self.values.reshape(-1)[64*self.rank[ids]+k]

    def footprint(self,cells):
        z=self.get(cells)
        n=adjacent(self.p,cells)
        reverse=adjacent(self.p,n.ravel()).reshape(len(cells),4,4)
        assert np.all((reverse==cells[:,None,None]).any(2))
        h=self.get(n)
        assert np.all(z>0) and np.array_equal(np.isin(n,cells),h>0)
        dry=h>0
        a,b=np.nonzero(dry)
        g=csr_matrix((np.ones(len(a)),(a,np.searchsorted(cells,n[a,b]))),shape=(len(z),len(z)))
        assert connected_components(g,directed=False)[0]==1
        face,side=np.nonzero(~dry)
        dep=-h[~dry]
        assert len(dep)>0
        # Spherical lengths are independent of planar frame. Integrate each wet face in four arcs.
        v=cells[face]
        parent,k=np.divmod(v,64)
        x=parent%256+(k%8-3.5)/8
        y=parent//256+(k//8-3.5)/8
        dx,dy=np.array([[1,-1,0,0],[0,0,1,-1]])[:,side]/8
        def at(t):
            return xyz(x+.5*dx+t*dy,y+.5*dy-t*dx)
        meters=sum(arc(at(t),at(t+.25)) for t in [-.5,-.25,0.,.25])
        # Do not silently drop physical faces that happen to have identical center addresses.
        repeated=np.flatnonzero((np.diff(np.sort(n,axis=1),axis=1)==0).any(1))
        def avg(v):
            return dict(min=float(v.min()),mean=float(v.mean()),max=float(v.max()))
        return dict(cells=len(z),shore=len(dep),meanSlope=float(8*np.max(abs(z[:,None]-h),axis=1).mean()),
                    elevation=avg(z),depth=avg(dep),km=float(meters.sum()/1000),m2=len(z)*self.p.area/64,
                    doubled=[dict(cell=int(cells[k]),faces=n[k].tolist()) for k in repeated],
                    geom=digest(cells,z,n,h))
