"""Isolate spatial sampling, with conservative overlaps of the native sphere and the archive grid."""
from pathlib import Path
import numpy as np
from scipy import sparse
import json,sys
from sphere import xyz,N,R
from wind_gauge_fit import check,cases,build,bind,PRIMARY,SITES,centers,stats,Planet,content,read,E
from synoptic_cov import EARTH_RADIUS_KM
from weather_archive import surroundings,FEATURE_NAMES
from wind_material import decode_material

VERSION='lab-wind-area-1'
LOCATION,AREA=centers(SITES)
K=len(SITES)
assert K==128*64 and abs(R/1000-EARTH_RADIUS_KM)<.01


def mapping(n,turn=0.):
    # Equal-area quadrature on the two charts, with periodic receivers at longitude = 0.
    by,bx=np.divmod(np.arange(N),256)
    # Resolve longitudinal narrowing using the ratio of the physical widths.
    # Do not let the polar singularity set the scale below the final band centre.
    lat=xyz(bx,by)[:,2]
    width=np.maximum(np.sqrt(1.-lat*lat),np.sin(np.pi/128))
    ratio=np.sqrt(4*np.pi/N)/(np.pi/64*width)
    factor=2**np.maximum(0,np.ceil(np.log2(ratio)).astype(int))
    parts=[]
    cols=[]
    for f in np.unique(factor):
        count=int(f*n)
        off=(np.arange(count)+.5)/count-.5
        seq=np.flatnonzero(factor==f)
        step=max(1,2**19//count**2)
        for j in range(0,len(seq),step):
            ids=seq[j:j+step]
            h=xyz(bx[ids,None,None]+off[None,None,:],by[ids,None,None]+off[None,:,None])
            u=np.floor(np.arctan2(h[...,1],h[...,0])*64/np.pi+.5+turn).astype(int)%128
            v=np.floor(np.arcsin(h[...,2])*64/np.pi+32).astype(int)
            assert v.min()>=0 and v.max()<=63
            dest=(64*u+v).ravel()
            src=np.repeat(np.arange(len(h)),count*count)
            parts.append(sparse.csr_matrix((np.ones(len(dest)),(dest,src)),shape=(K,len(h)))/(count*count))
            cols.append(ids)
    a=sparse.hstack(parts,format='csr')[:,np.argsort(np.concatenate(cols))]
    a.sort_indices()
    verify(a)
    return a


def verify(a):
    if (a.shape!=(K,N) or not np.isfinite(a.data).all() or a.data.min()<=0 or
            not np.array_equal(a.T@np.ones(K),np.ones(N)) or (a@np.ones(N)<=0).any()):
        raise ValueError('missing or duplicated area')


def grid(a):
    h=a@np.ones(N)/N
    diff=h-AREA/AREA.sum()
    return dict(pairs=len(a.data),sha=content(dict(i=a.indices,ptr=a.indptr,amount=a.data)),
        absolute=float(abs(diff).sum()),peak=float(abs(diff/(AREA/AREA.sum())).max()))


def project(a,x,g):
    verify(a)
    h=a@np.ones(N)
    inp=x.reshape(N,36,len(FEATURE_NAMES))
    out=np.empty((K,36,len(FEATURE_NAMES)))
    out[:,:,5:7]=inp[0,:,5:7]
    assert np.all(inp[:,:,5:7]==inp[0,:,5:7])
    error=[]
    for j in (0,1,7):
        z=inp[...,j]
        avg=(a@z)/h[:,None]
        out[...,j]=avg
        total=(h@avg)
        diff=(total-z.sum(axis=0))/N
        np.testing.assert_allclose(total,z.sum(axis=0),atol=1.e-9,rtol=3.e-12)
        error.append(float(np.max(abs(diff))))
    out[...,2:4]=g[:,None,:]
    out[...,4]=LOCATION[:,2,None]
    out[...,8]=surroundings(LOCATION,AREA,out[:,0,7])[:,None]
    return out.reshape(K,4,9,-1),h,error


def summary(data):
    return sum(a['area']*a['outside'] for a in data.values())


def differences(t,a,x,y):
    # Prefix interventions share physical overlap and weight. Their order is part of the test.
    steps=['raw','position','fraction','vicinity','temperature','vapour']
    shift=[(),(2,3,4),(7,),(8,),(0,),(1,)]
    b=a.tocoo()
    result=np.zeros((len(steps),4))
    for j in range(0,len(b.data),4096):
        sl=slice(j,j+4096)
        u=x[b.col[sl]].reshape(-1,len(FEATURE_NAMES)).copy()
        v=y[b.row[sl]].reshape(u.shape)
        weight=np.repeat(b.data[sl],36)/(N*36)
        old=None
        for k,fields in enumerate(shift):
            if k:
                for f in fields:
                    u[:,f]=v[:,f]
            leaf,_=decode_material(t,u)
            lo,hi=t['bands'][leaf].transpose(1,0,2)
            gap=((u<lo)|(u>hi)).any(1)
            if old is None:
                old=gap
                previous=leaf
            result[k]+=np.array([weight@gap,weight@(gap&~old),weight@(~gap&old),weight@(leaf!=previous)])
            old,previous=gap,leaf
        assert np.array_equal(u,v)
    np.testing.assert_allclose(np.diff(result[:,0]),result[1:,1]-result[1:,2],atol=1.e-12)
    return {k:dict(zip(('outside','added','removed','changed'),row.tolist())) for k,row in zip(steps,result)}


def summarize(t,g,x,maps,ref):
    samples={}
    prev=None
    for name,a in maps.items():
        y,h,err=project(a,x,g)
        d=stats(t,y,h)
        item=dict(outside=summary(d),means=err,classes=d,fields=content(dict(measured=y)))
        if prev is not None and name!='shift':
            item['change']=np.average(abs(y-prev).mean((1,2)),weights=h,axis=0).tolist()
        samples[name]=item
        if name=='32':
            stages=differences(t,a,x,y)
            assert abs(stages['raw']['outside']-summary(ref))<2.e-12
            assert abs(stages['vapour']['outside']-summary(d))<2.e-12
        prev=y
    return dict(measured=samples,stages=stages)


def run(root,indices):
    results=[]
    tables,g=check(root)
    t=tables['both']
    maps={str(i):mapping(i) for i in (8,16,32)}
    maps['shift']=mapping(32,.5)
    grids={k:grid(a)for k,a in maps.items()}
    # A whole cell rotation is a permutation. A half cell is a change of footprint.
    test=mapping(8,1.)
    assert (test[np.roll(SITES,-64)]!=maps['8']).nnz==0
    for mode in ('missing','duplicate'):
        a=maps['8'].copy()
        a.data[0]*=0 if mode=='missing' else 2
        try:
            verify(a)
        except ValueError:
            continue
        raise AssertionError('bad area retained')
    base=read(E/'wind-gauge-test.json')
    p=Planet()
    print('grids',[(k,v['absolute'],v['peak'])for k,v in grids.items()],file=sys.stderr,flush=True)
    for k in indices:
        row=cases()[k][0][0][0]
        m,x,o,_,q,atm,_=bind(p,root,row)
        z=build(p,m,x,o,atm)
        ref=next(r for r in base['actual'] if r['seed']==row['seed'])
        assert content(dict(ctx=z))==ref['climate']
        item=summarize(t,g,z,maps,ref['arms']['both'])
        print(row['seed'],[round(e['outside'],4)for e in item['stages'].values()],file=sys.stderr,flush=True)
        results.append(dict(i=k,seed=m['seed'],context=ref['climate'],**item))
    return dict(version=VERSION,model=content(t),grids=grids,checks=3,worlds=results)


if __name__=='__main__':
    print(json.dumps(run(Path(sys.argv[1]),tuple(map(int,sys.argv[2:])) or PRIMARY),indent=1,allow_nan=False))
