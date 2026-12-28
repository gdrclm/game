"""Physical context for W4 on the sphere. No routing, admission scores or world identity labels."""
import sys
import json
from pathlib import Path
import numpy as np
from scipy.spatial import cKDTree
from scipy.sparse import csr_matrix
from weather import columns
from background import exclude,inputs as old_inputs,MODE,E
from air_verify import Planet,N,SHAPE,read,fingerprint,verify,content
from wind_law import decode,law,save
from wind_moments import moments
from weather_archive import FEATURE_NAMES
from sphere import R
from condensable import VERSION as PROFILE

VERSION='conditional-wind-climate-1'


def reach():
    return read(E/'synoptic-cov.json')['km']/(.001*R)


def land_around(p,dry):
    # The covariance footprint is in surface-distance units, independent of resolution.
    a=reach()
    u=a*np.sqrt(-np.log(np.finfo(float).eps)/2.)
    tree=cKDTree(p.xyz)
    result=np.empty(N)
    for k in range(0,N,512):
        sl=slice(k,k+512)
        mat=cKDTree(p.xyz[sl]).sparse_distance_matrix(tree,u,output_type='coo_matrix')
        v=np.exp(-2.*(mat.data/a)**2)
        U=csr_matrix((v,(mat.row,mat.col)),shape=mat.shape)
        weight=U@np.ones(N)
        assert np.all(weight>0)
        result[sl]=(U@dry)/weight
    if np.any((result<0)|(result>1.)):
        raise ValueError('invalid surrounding land')
    return result


def build(p,m,x,obs,atm):
    # Surface pressure over a mountain is not a mean-sea-level pressure.
    z=x['z']
    dry=(z>0).astype(float)
    thermal=(1-(abs(p.lat)/(np.pi/2))**1.18).reshape(SHAPE)
    _,levels=columns(np.zeros(SHAPE),thermal,np.zeros(SHAPE))
    ref=levels[0].p.ravel()
    assert np.array_equal(ref[z<=0],atm['pressurePa'][z<=0])
    t,v=[exclude(atm[key][:,:,np.arange(N)]) for key in ('temperatureK','vapourKgM2')]
    wind=obs['windSpeed'][8:]
    assert np.allclose(wind,wind[:1],rtol=0.,atol=1.e-10)
    fraction=land_around(p,dry)
    meta=(ref,wind[:,None,:],np.sin(p.lat),np.array([1.,0.,-1.,0.])[:,None,None],
        np.array([0.,1.,0.,-1.])[:,None,None],dry,fraction)
    return np.moveaxis(np.stack((t,v,*[np.broadcast_to(z,t.shape) for z in meta]),3),2,0).copy()


def diagnose(table,m,x):
    i=decode(table,x)
    low=x<table['low']
    high=x>table['high']
    beyond=low|high
    local=(x<m['low'][i])|(x>m['high'][i])
    unsupported=np.where(x[:,7]==1,m['land'][i],m['marine'][i])==0
    return dict(leaf=i.astype(np.int16),outside=beyond.any(1),offLeaf=local.any(1),
                missing=unsupported,peak=m['peak'][i],sd=m['sd'][i],
                gale=m['gale'][i],storm=m['storm'][i]),low,high


def report(out,p,table,m,seed,*,mode=MODE):
    base,x,o,_,fields,atlas,_=verify(p,out,seed,version=PROFILE,mode=mode)
    full=build(p,base,x,o,atlas)
    previous=old_inputs(p,base,x,o,fields,atlas)
    assert np.array_equal(full[previous['cells'],:,:,:7],previous['x'])
    shape=full.shape[:-1]
    ctx=full.reshape(-1,len(FEATURE_NAMES))
    arrays,low,high=diagnose(table,m,ctx)
    wet=previous['cells']
    opening=np.zeros(shape,np.int32)
    opening[wet]=previous['opened']
    n=base['steps']
    assert 0<opening.max()<=n
    result={k:v.reshape(shape) for k,v in arrays.items()}
    for k in ('peak','sd','gale','storm'):
        a=result[k]
        assert a.shape==(N,4,9) and np.isfinite(a).all() and a.min()>=0 and a.max()<=1
    assert (result['storm']<=result['gale']).all()
    # The categorical bin never selects the driving noise.
    def summary(cells):
        annual=result['peak'][cells].mean((1,2))
        def count(k):
            return int(result[k][cells].sum())
        def duration(k):
            return int(opening[cells][result[k][cells]].sum())
        def by(a):
            return a.reshape(N,4,9,-1)[cells].sum((0,1,2)).tolist()
        return dict(cells=len(cells),blocks=36*len(cells),leafCount=len(np.unique(result['leaf'][cells])),
            low=by(low),high=by(high),missing=count('missing'),outside=count('outside'),remote=count('offLeaf'),
            liquid=int(opening[cells].sum()),unsupportedLiquid=duration('missing'),outsideLiquid=duration('outside'),
            avg=float(annual.mean()),spread=float(annual.std()),min=float(annual.min()),max=float(annual.max()),
            gale=float(result['gale'][cells].mean()),storm=float(result['storm'][cells].mean()),
            variability=float(result['sd'][cells].mean()),thermal=[float(full[cells,:,:,0].min()),float(full[cells,:,:,0].max())])
    coast=wet[(x['z'][p.neighbors[wet]]>0.).any(1)]
    dry=np.flatnonzero(x['z']>0)
    proof=dict(version=VERSION,seed=seed,origin=fingerprint(base),surface=base['origin'],calendar=mode,
               streams=fingerprint(base['streams']),wind=base['flow']['wind'],clock=base['measuredAtmosphere'],
               W=fingerprint(base['W']),law=content(table),moments=content(m),mesh=p.hash,
               signature=content(dict(ctx=full)),evidence=content(result),water=summary(wet),
               shore=summary(coast),land=summary(dry),footprintKm=float(reach()*R/1000))
    save(str(out/mode/f'{seed}-wind-load.npz'),**result)
    print(seed,proof['water']['outside'],proof['water']['missing'],proof['land']['missing'],file=sys.stderr,flush=True)
    return proof


if __name__=='__main__':
    out=Path(sys.argv[1])
    table=law(out)
    profile,_=moments(out,table)
    p=Planet()
    print(json.dumps([report(out,p,table,profile,int(s)) for s in sys.argv[2:]],indent=1,allow_nan=False))
