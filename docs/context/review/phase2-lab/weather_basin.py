"""Physical water components with no Cartesian frame edge or fictitious polar coast."""
import numpy as np
from scipy.sparse.csgraph import connected_components
from scipy.sparse import csr_matrix
from sphere import xyz,N,R
from coast_metric import measure
from coast_physics import require

SCALES=(4,8,16)


def footprint(p):
    cells=np.arange(N)[:,None]
    return measure(cells%256,cells//256,np.arange(4)[None,:],1.,32)


def grid(p,x,sea):
    z=x['z']
    dry=z>0
    require(sea.shape==(N,) and np.isfinite(z).all() and np.array_equal(dry,sea<0),'basin mask')
    a,b=np.nonzero(~dry[:,None]&~dry[p.neighbors])
    mat=csr_matrix((np.ones(len(a)),(a,p.neighbors[a,b])),shape=(N,N))
    _,labels=connected_components(mat,directed=False)
    ids=np.flatnonzero(~dry)
    _,start,where,count=np.unique(labels[ids],return_index=True,return_inverse=True,return_counts=True)
    require(np.array_equal(ids[start][where],sea[ids]),'wrong water component')
    main=int(ids[start[np.argmax(count)]])
    fine=x['fineZ'].reshape(len(x['fineIds']),-1)
    require(np.isfinite(fine).all() and np.all((fine>0)==dry[x['fineIds'],None]),'mixed subdivisions')
    require(np.array_equal(z>0,x['before']>0),'carved shoreline needs new marine support')
    return main,ids


def elongations(wet,label,n,k):
    """Integrate spatial covariance of unit directions on the equal-area grid, in batches."""
    shifts=(np.arange(k)+.5)/k-.5
    i,j=np.meshgrid(shifts,shifts)
    sums=np.zeros((n,3))
    products=np.zeros((n,3,3))
    for pos in range(0,len(wet),1024):
        cells=wet[pos:pos+1024]
        cluster=label[pos:pos+1024]
        a=xyz(cells[:,None]%256+i.ravel(),cells[:,None]//256+j.ravel())
        np.add.at(sums,cluster,a.mean(1))
        np.add.at(products,cluster,np.einsum('ijk,ijl->ikl',a,a)/(k*k))
    count=np.bincount(label)
    means=sums/count[:,None]
    centered=products/count[:,None,None]-means[:,:,None]*means[:,None,:]
    value=np.linalg.eigvalsh(centered)
    require(np.all(value[:,1]>0),'unsupported directions')
    return np.sqrt(value[:,2]/value[:,1]),centered


def geometry(p,x,sea,width):
    main,wet=grid(p,x,sea)
    dry=sea<0
    coast=dry[p.neighbors[wet]]
    keys,label,counts=np.unique(sea[wet],return_inverse=True,return_counts=True)
    length=np.bincount(label,weights=(width[wet]*coast).sum(1))
    faces=np.bincount(label,weights=coast.sum(1)).astype(int)
    total=np.bincount(label,weights=width[wet].sum(1))
    ratio=length/total
    area=counts*p.area/1e6
    compact=4*np.pi*area*(1.-counts/N)/length**2
    require(np.all((ratio>0)&(ratio<=1)) and np.all((compact>0)&(compact<=1.)),'unsupported enclosure')
    require(int(faces.sum())==int((dry[:,None]&~dry[p.neighbors]).sum()),'missing opposite face')
    left=np.sum(width*dry[:,None]*~dry[p.neighbors])
    require(abs(left-length.sum())<=1.e-6,'perimeter mismatch')
    values={}
    for k in SCALES:
        values[k],shape=elongations(wet,label,len(keys),k)
    first,mid,last=values.values()
    # Changing the frame must leave both eigenvalues invariant.
    m=np.array([[.6,.8,0.],[0.,0.,1.],[.8,-.6,0.]])
    test=np.linalg.eigvalsh(m@shape@m.T)
    changed=abs(last-np.sqrt(test[:,2]/test[:,1]))
    require(changed.max()<1.e-8,'frame artifact')
    rows=[]
    for j,key in enumerate(keys):
        rows.append(dict(anchor=int(key),open=bool(key==main),cells=int(counts[j]),boundary=int(faces[j]),
                  areaKm2=float(area[j]),lengthKm=float(length[j]),sidesKm=float(total[j]),
                  compactness=float(compact[j]),enclosure=float(ratio[j]),samples=[float(v[j]) for v in values.values()]))
    adj=sea[p.neighbors]
    wetFaces=(adj>=0).sum(1)
    openFaces=(adj==main).sum(1)
    cut=np.any((np.arange(N)[:,None]//256==p.neighbors//256)&
               (np.arange(N)[:,None]%256+p.neighbors%256==255)&(adj>=0),axis=1)
    diff=dict(k=list(SCALES),main=main,basins=len(rows),edges=int(faces.sum()),km=float(left),
              single=int((counts==1).sum()),bankAtSeam=int((dry&cut).sum()),dryCells=int(dry.sum()),
              dryShore=int((dry&(wetFaces>0)).sum()),rotation=float(changed.max()),
              first=float(np.max(abs(mid-first)/mid)),last=float(np.max(abs(last-mid)/last)),
              hazard=float(np.max(abs(np.minimum(last,5.)-np.minimum(mid,5.)))*.1/4),
              maxShape=rows[int(np.argmax(last))])
    return dict(rows=rows,wet=wetFaces,open=openFaces,summary=diff)
