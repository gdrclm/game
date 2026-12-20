"""Global mesh controls, including actual cross-chart and near-pole transport."""
import json
import numpy as np
from scipy.sparse.csgraph import shortest_path
from scipy import sparse
from sphere import Planet,arc,xyz,Flow,N,R,SHAPE,dot


def check():
    p=Planet()
    y,x=np.divmod(np.arange(N),256)
    mask=p.seam
    i,j=p.i,p.j
    assert np.isclose(p.area*N,4*np.pi*R**2,rtol=1e-14)
    # Interior vertices of a 2-chart sphere, counting shared boundary once.
    assert 2*129**2-512-len(i)+N==2
    assert np.array_equal(p.neighbors.shape,[N,4])
    assert np.all(np.bincount(np.r_[i,j])==4)
    for dx,dy in [(0,0),(.125,.375),(-.25,-.375)]:
        other=(x+128)%256
        assert np.allclose(xyz(other+dx,y+dy),xyz(x+dx,y+dy)*[-1,-1,1],atol=2e-15)
    assert np.max(abs(p.xyz[p.neighbors].sum(axis=1)-4*p.xyz))<.1
    assert np.allclose(xyz([63.5,191.5],-.5),[0,0,1])
    assert np.allclose(xyz([63.5,191.5],127.5),[0,0,-1])
    assert abs(dot(p.mid,p.normal)).max()<1e-7
    # Solid-body rotation about a tilted axis. Rotate the physical experiment
    # by 180 degrees about the spin coordinate, including the scalar tracer.
    wind=np.cross([1.,2.,3.],p.xyz)
    a=1e4+500*p.xyz[:,1]
    tracer=12+9*p.xyz[:,0]
    perm=y*256+(x+128)%256
    assert np.array_equal(perm[perm],np.arange(N))
    q,info=p.project(a,wind)
    q2,_=p.project(a[perm],wind[perm]*[-1,-1,1])
    f,h=Flow(p,a,q),Flow(p,a[perm],q2)
    dt=min(f.limit,h.limit)*.75
    ref=f.advance(tracer,dt)[0]
    actual=h.advance(tracer[perm],dt)[0][perm]
    assert np.allclose(actual,ref,rtol=0,atol=1e-11)
    assert abs(ref.sum()/tracer.sum()-1)<1e-14
    err=abs(f.advance(.03*a,dt)[0]/(.03*a)-1).max()
    assert err<1e-13
    # The same control on uniform air checks a constant per-area field.
    flat=np.ones(N)
    flux,_=p.project(flat,wind)
    carrier=Flow(p,flat,flux)
    assert abs(carrier.advance(flat,carrier.limit*.7)[0]-1).max()<1e-13
    try:
        f.advance(tracer,2*f.limit)
    except ValueError:
        pass
    else:
        raise AssertionError('CFL')
    probes=[]
    for label,region in [('north',p.lat[i]>np.deg2rad(88)),('south',p.lat[i]<np.deg2rad(-88)),
                         ('outer',x[i]==0)]:
        e=np.argmax(np.where(mask&region,abs(q),-1))
        assert mask[e] and region[e]
        u,v=(i[e],j[e]) if q[e]>0 else (j[e],i[e])
        parcel=np.zeros(N)
        parcel[u]=1.
        carried=f.advance(parcel,dt)[0]
        assert carried[v]>0 and abs(carried.sum()-1)<1e-14
        # A slope and a two-cell wet passage on that same edge.
        z=np.full(N,2.)
        z[u],z[v]=1.,-1.
        assert p.drainage(z)[0].ravel()[u]==v
        z[u]=-1.
        wet=(z[i]<0)&(z[j]<0)
        graph=sparse.csr_matrix((p.distance[wet],(i[wet],j[wet])),shape=(N,N))
        path=shortest_path(graph,indices=u,directed=False)[v]
        assert np.isclose(path,p.distance[e])
        probes.append(dict(where=label,donor=int(u),receiver=int(v),fraction=float(carried[v]),routeM=float(path)))
    fine=Planet(8)
    return dict(mesh=p.hash,cells=N,faces=len(i),sharedFaces=int(mask.sum()),areaM2=p.area,
        faceLengthM=[float(p.length.min()),float(p.length.max())],
        lengthChange8=float(abs(fine.length/p.length-1).max()),
        centroidDistanceM=[float(p.distance.min()),float(p.distance.max())],
        rotationAbsolute=float(abs(actual-ref).max()),uniformRatioError=float(err),
        transfer=probes,projection=info)


if __name__=='__main__':
    print(json.dumps(check(),indent=1,allow_nan=False))
