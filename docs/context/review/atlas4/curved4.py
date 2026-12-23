"""Curved-footprint alternative to a clipped integer bounding box."""
import numpy as np
from settings import HERE
from sphere import xyz,R,N
from pin import digest


def lambert(p,cells):
    """Equal-area projection of the true external faces, centred on the physical centroid."""
    if len(cells)==0 or len(cells)!=len(set(cells)):
        raise ValueError('incomplete catchment')
    ids=np.sort(cells)
    centre=p.xyz[ids].sum(0)
    if np.linalg.norm(centre)<1e-10:
        raise ValueError('nonlocal cover')
    centre/=np.linalg.norm(centre)
    east=np.cross([0,0,1.],centre)
    if np.linalg.norm(east)<1e-10:
        raise ValueError('ambiguous bearing')
    east/=np.linalg.norm(east)
    basis=np.stack([east,np.cross(east,centre)])
    a,d=np.nonzero(~np.isin(p.neighbors[ids],ids))
    c=ids[a]
    dx,dy=np.array([[1,-1,0,0],[0,0,1,-1]])[:,d,None]
    x,y=(c%256)[:,None],(c//256)[:,None]
    inside=len(ids)*p.area
    def grid(n):
        t=np.linspace(-.5,.5,n+1)
        u=xyz(x+dx/2+dy*t,y+dy/2-dx*t).reshape(-1,3)
        dot=u@centre
        if not len(dot) or dot.min()<=0:
            raise ValueError('nonlocal rim')
        q=(u@basis.T)*(R*np.sqrt(2/(1+dot)))[:,None]
        area=float(np.prod(np.ptp(q,axis=0)))
        if not area>=inside:
            raise ValueError('insufficient envelope')
        return dict(parts=n,boxM2=area,fill=inside/area)
    samples=[grid(n) for n in (4,16,64,256)]
    # Bound the remaining change in the measured quantity, not admission.
    if abs(samples[-1]['fill']-samples[-2]['fill'])>1e-4:
        raise ValueError('unresolved envelope')
    return dict(boundary=digest(c,d),centre=centre.tolist(),areaM2=inside,
                cover=samples,ratio=samples[-1]['fill'])
