"""Conservative reconstruction on both charts. No invented bathymetric features."""
import numpy as np
from sphere import N,dot
from transport import digest


def refine(p,data):
    z=data['z'].ravel()
    dry=z>0
    coast=(dry[:,None]!=dry[p.neighbors]).any(axis=1)
    ids=np.flatnonzero(coast|coast[p.neighbors].any(axis=1))
    # Center gradients are limited by the actual neighbors and by sea level.
    # Parent sign and integral are preserved even at polar chart transitions.
    n=p.neighbors[ids]
    a=z[ids,None]
    delta=z[n]-a
    x,y=np.meshgrid((np.arange(8)-3.5)/8,(np.arange(8)-3.5)/8)
    shift=(.5*(delta[:,0]-delta[:,1]))[:,None,None]*x+(.5*(delta[:,2]-delta[:,3]))[:,None,None]*y
    limit=np.minimum(np.minimum(-delta.min(axis=1),delta.max(axis=1)),abs(a[:,0])*(1-4*np.finfo(float).eps))
    factor=np.maximum(0,np.minimum(1,limit/np.maximum(abs(shift).max(axis=(1,2)),1e-300)))
    fine=a[:,:,None]+shift*factor[:,None,None]
    assert np.array_equal(fine>0,np.broadcast_to((a>0)[:,:,None],fine.shape))
    assert np.allclose(fine.mean(axis=(1,2)),a[:,0],rtol=1e-14,atol=1e-16)
    # At east/west boundaries row order is unchanged. Along north/south
    # the partner is reflected horizontally and shares the same edge.
    k=np.arange(64,dtype=np.int32).reshape(8,8)
    src=ids[:,None,None].astype(np.int32)*64+k
    adj=src[...,None]+np.array([1,-1,8,-8],np.int32)
    adj[:,:,-1,0]=64*n[:,0,None]+k[:,0]
    adj[:,:,0,1]=64*n[:,1,None]+k[:,-1]
    adj[:,-1,:,2]=64*n[:,2,None]+np.where((ids//256==127)[:,None],k[-1,::-1],k[0])
    adj[:,0,:,3]=64*n[:,3,None]+np.where((ids//256==0)[:,None],k[0,::-1],k[-1])
    rank=np.full(N,-1)
    rank[ids]=np.arange(len(ids))
    for j in range(4):
        t=adj[...,j]
        loc=rank[t//64]
        rev=adj[loc,t%64//8,t%8]
        assert np.all((loc<0)|(rev==src[...,None]).any(axis=-1))
    area=p.area/64
    assert np.isclose(len(ids)*64*area+(N-len(ids))*p.area,N*p.area)
    return dict(ids=ids,z=fine,area=area,neighbors=adj,**{k:data[k] for k in ('bed','owners','uplift')})
