"""Estimate a stationary time and spatial copula on the development sector only."""
from pathlib import Path
import sys
import json
from hashlib import sha256
import numpy as np
from scipy.stats import rankdata
from scipy.special import ndtri,ndtr
from scipy.optimize import minimize_scalar
from scipy.spatial import cKDTree
from scipy.sparse import csr_matrix
from wind2 import load

EARTH_RADIUS_KM=6371.0088 # IUGG mean radius, length conversion for ERA grid only
VERSION='phase2-lab-synoptic-3'


def centers(sites):
    lon,idx=np.divmod(sites,64)
    latitude=(idx+.5)*np.pi/64-np.pi/2
    longitude=lon*np.pi/64
    return np.stack((np.cos(longitude)*np.cos(latitude),np.sin(longitude)*np.cos(latitude),
                  np.sin(latitude)),axis=1),np.cos(latitude)


def neighbors(sites,axis,offset=1):
    lon,idx=np.divmod(sites,64)
    to=((lon+offset)%128)*64+idx if axis=='east' else lon*64+idx+offset
    assert np.all(np.diff(sites)>0)
    target=np.searchsorted(sites,to)
    ok=(target<len(sites))&(sites[np.minimum(target,len(sites)-1)]==to)
    if axis=='north':
        ok&=(idx+offset)<64
    return np.flatnonzero(ok),target[ok]


def root_measure(root):
    d=load(root,[2019,2020])
    mask=d['site']//64<96
    sites=np.unique(d['site'][mask])
    centers0,area=centers(sites)
    assert np.allclose(d['width'][mask].reshape(2,len(sites),36),area[None,:,None])
    quarters=d['speed'][mask].reshape(2,len(sites),4,360)
    assert len(quarters)*len(sites)*36==225288
    ranks=rankdata(quarters,method='average',axis=3)
    z=ndtri((ranks-.5)/360)
    assert np.isfinite(z).all()
    # Correlation across each full quarter; discard pairs crossing its boundary.
    variance=np.mean(z*z,axis=(0,2,3))
    def memory(lag):
        l=z[:,:,:,:-lag]
        r=z[:,:,:,lag:]
        numerator=np.mean(l*r,axis=(0,2,3))
        denominator=np.sqrt(np.mean(l*l,axis=(0,2,3))*np.mean(r*r,axis=(0,2,3)))
        return float(np.average(numerator/denominator,weights=area))
    time={str(lag):memory(lag) for lag in (1,2,4,8,12,16,20,40)}
    items={}
    for axis in ('east','north'):
        for lag in (1,2,4,8):
            a,b=neighbors(sites,axis,lag)
            distance=np.linalg.norm(centers0[a]-centers0[b],axis=1)
            corr=np.mean(z[:,a]*z[:,b],axis=(0,2,3))/np.sqrt(variance[a]*variance[b])
            weight=np.sqrt(area[a]*area[b])
            items[axis+'-'+str(lag)]=(a,b,distance,corr,weight)
    groups=[items[k+'-1'] for k in ('east','north')]
    def loss(L):
        return sum(np.dot((np.exp(-(r/L)**2)-v)**2,w)for _,_,r,v,w in groups)
    # Search all angular scales from the shortest observed chord to diameter.
    result=minimize_scalar(loss,bounds=(min(r.min() for _,_,r,_,_ in groups),2.),method='bounded',
                           options={'xatol':1.e-12})
    assert result.success
    L=float(result.x)
    K=kernel(centers0,area,L)
    details={}
    for key,(a,b,r,v,w) in items.items():
        E=lambda x:float(np.average(x,weights=w))
        observed=np.exp(-(r/L)**2)
        discrete=np.asarray(K[a].multiply(K[b]).sum(axis=1)).ravel()
        details[key]=dict(pairs=len(a),km=E(r)*EARTH_RADIUS_KM,original=E(v),target=E(observed),
            continuousRms=E((observed-v)**2)**.5,realized=E(discrete),
            discreteRms=E((discrete-v)**2)**.5)
    assert 0<time['1']<1 and 0<L<2
    return dict(trainingYears=[2019,2020],developmentSites=len(sites),version=VERSION,
                lags=time,scaleChord=L,km=L*EARTH_RADIUS_KM,spatial=details)


def kernel(x,area,L):
    x=np.asarray(x,float)
    if (x.ndim!=2 or x.shape[1]!=3 or area.shape!=(len(x),) or not np.isfinite(area).all()
            or np.any(area<=0) or not np.allclose(np.sum(x*x,axis=1),1.,atol=2e-14,rtol=0.)
            or not np.isfinite(L) or L<=0):
        raise ValueError('invalid spherical support')
    reach=L*np.sqrt(-np.log(np.finfo(float).eps)/2.)
    tree=cKDTree(x)
    mat=tree.sparse_distance_matrix(tree,reach,output_type='coo_matrix')
    i,j=mat.row,mat.col
    raw=np.exp(-2.*(mat.data/L)**2)*np.sqrt(area[j])
    rownorm=np.sqrt(np.bincount(i,raw*raw))
    weights=raw/rownorm[i]
    K=csr_matrix((weights,(i,j)),shape=mat.shape)
    assert np.allclose(np.asarray(K.multiply(K).sum(axis=1)),1.,rtol=4e-14,atol=0.)
    return K


def normals(seed,year,ids,length):
    if (type(seed)!=int or not 0<=seed<=0xffffffff or not isinstance(year,int) or
            len(np.unique(ids))!=len(ids) or not len(ids) or type(length)!=int or length<=0):
        raise ValueError('invalid synoptic address')
    ns=f'{seed}/macro.geography.weather/{VERSION}/{year}/'
    def series(k):
        key=int.from_bytes(sha256((ns+str(int(k))).encode('ascii')).digest()[:16],'big')
        return np.random.Generator(np.random.Philox(key)).standard_normal(length)
    return np.stack([series(k) for k in ids])


def autoregress(noise,rho):
    if not (0<=rho<1) or not np.isfinite(noise).all():
        raise ValueError('time series')
    result=noise.copy()
    scale=np.sqrt(1.-rho**2)
    for i in range(1,noise.shape[1]):
        result[:,i]=rho*result[:,i-1]+scale*noise[:,i]
    return result


def signals(calibration,seed,year,sites,n,*,scope=None):
    if calibration['version']!=VERSION:
        raise ValueError('unrecognized source')
    coords,area=centers(sites) if scope is None else scope
    K=kernel(coords,area,calibration['scaleChord'])
    L=calibration['lags']['1']
    independent=normals(seed,year,sites,n)
    joint=np.empty_like(independent)
    for j in range(0,n,64):
        joint[:,j:j+64]=K@independent[:,j:j+64]
    return dict(independent=ndtr(independent),space=ndtr(joint),time=ndtr(autoregress(independent,L)),
                both=ndtr(autoregress(joint,L)))


def test(cfg):
    ids=np.array([0,5,163,247,8191,1440])
    time=signals(cfg,2027808484,2021,ids,64)
    assert np.array_equal(normals(12,2,ids,32)[:,0:16],normals(12,2,ids[::-1],16)[::-1])
    assert not np.array_equal(normals(12,2,ids,32),normals(12,3,ids,32))
    assert np.array_equal(time['space'][:,0],time['both'][:,0])
    assert np.array_equal(time['independent'][:,0],time['time'][:,0])
    for key,v in signals(cfg,2027808484,2021,ids,64).items():
        assert np.array_equal(time[key],v)
    same=np.array([[1.,0.,0.],[1.,0.,0.]])
    S=kernel(same,np.ones(2),cfg['scaleChord'])
    assert np.allclose(S.toarray(),np.sqrt(.5),rtol=1.e-14)
    try:
        kernel(same,np.zeros(2),cfg['scaleChord'])
    except ValueError:
        return
    raise AssertionError('missing cell')


if __name__=='__main__':
    cfg=root_measure(Path(sys.argv[1]))
    test(cfg)
    print(json.dumps(cfg,indent=1,allow_nan=False))
