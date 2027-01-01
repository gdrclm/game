"""Independent test of delivery, including exact absence of one source class."""
from pathlib import Path
import json
import sys
import numpy as np
from scipy.sparse import csr_matrix
from roots import ALL,snapshot
from sphere import Planet
from crust import movement,birth,inputs,address
from pin import digest
from terrain4 import split


def shares(matrix,source):
    if not (matrix.shape[1:]==source.shape and np.isfinite(source).all()
       and np.all((source==0)|(source==1)) and np.isfinite(matrix.data).all() and (matrix.data>=0).all()):
        raise ValueError('invalid class transport')
    # The unmodified operator is a sparse column-stochastic map.
    if not np.allclose(matrix.sum(axis=0).A1,1.,rtol=0.,atol=1.e-13):
        raise ValueError('material transfer is not closed')
    land=matrix@source
    ocean=matrix@(1.-source)
    summed=land+ocean
    if not (np.isfinite(summed).all() and (summed>0).all()):
        raise ValueError('unbacked cell')
    land=land/summed
    ocean=ocean/summed
    assert np.max(abs(land+ocean-1.))<=np.finfo(float).eps
    return land,ocean


def source_check(mat,q):
    # Independent row inspection. A positive contribution must have a positive donor edge.
    contacts=np.repeat(np.arange(mat.shape[0]),np.diff(mat.indptr))
    mask=(mat.data>0)&(q[mat.indices]==0)
    return np.bincount(contacts[mask],minlength=mat.shape[0])


def tests():
    a=np.array([1.,0.])
    for eps in (.125,2.**-56,2.**-71,0.):
        w=csr_matrix([[1.,eps],[0.,1.-eps]])
        q,b=shares(w,a)
        assert np.array_equal(b>0,source_check(w,a)>0)
        assert b[0]==eps/(1.+eps) and q[1]==0. and b[1]==1.
        assert np.array_equal(shares(w,1.-a)[1],q)
        if 0.<eps<2.**-53:
            assert 1.-q[0]==0. and b[0]>0
    for m,t in [(np.eye(2),np.array([.5,0.])),(np.eye(2),a*np.nan),
        (np.array([[1.,-1.],[0.,2.]]),a),(np.ones((2,2)),a),(np.array([[1.,1.],[0.,0.]]),a)]:
        try:
            shares(csr_matrix(m),t)
        except ValueError:
            continue
        raise AssertionError('bad source')


def verify(p,d,m,x):
    seed=m['seed']
    a,q,parent,roots,field=birth(p,d,seed)
    assert np.array_equal(parent,x['parent']) and np.array_equal(roots,x['roots'])
    assert digest(parent,roots,a,field)==m['geology']['source']
    owners,mat,strain,gap,shear,cfl=movement(p,inputs(seed)['motion'])
    assert address(mat)==m['geology']['motion'] and np.array_equal(strain,x['strain'])
    old=np.clip((mat@q)/(1.+strain),0.,1.)
    assert np.array_equal(old,x['q'])
    land,ocean=shares(mat,q)
    donor=source_check(mat,q)
    assert np.array_equal(ocean>0,donor>0)
    return donor,old,land,ocean


def audit(p,d,q,s):
    from roots import CONFIRMED
    m,x,obs,w=snapshot(p,q,s)
    donor,old,land,ocean=verify(p,d,m,x)
    before=x['meltDebit']>0
    area=np.where(x['strain']< -1.e-12,-x['strain'],0.)*ocean
    new=np.minimum(x['meltStock'],m['geology']['mantle']['referenceKgM2'])*area
    after=new>0
    bad=before&(donor==0)
    gain=(~before)&after
    assert not np.any(after&(donor==0)) and np.all((before&~after)==bad)
    assert np.array_equal((x['opening']>0)&(donor==0),bad|((x['meltStock']==0)&(x['opening']>0)&(donor==0)))
    legacy=x['feedZone']
    fresh=split(p,(),after)
    n=int(len(np.unique(fresh[after])))
    ghosts=[]
    diff=0
    partial=0
    largest=None
    for t in m['centres']:
        ids=legacy==legacy[t['peak']]
        assert ids.sum()==t['count']
        parts=np.unique(fresh[ids&after])
        if not len(parts):
            assert (bad[ids]).all()
            ghosts.append(t['id'])
        else:
            partial+=int((bad&ids).any())
            diff+=len(parts)-1
    if np.any(bad):
        j=int(np.argmax(np.where(bad,x['meltDebit'],0.)))
        largest=dict(site=j,categoricalContributors=int(donor[j]),q=float(old[j]),
                     creditedKgM2=float(x['meltDebit'][j]),verifiedKgM2=float(new[j]))
    print(s,len(ghosts),partial,diff,n,int(bad.sum()),int(gain.sum()),file=sys.stderr,flush=True)
    return dict(seed=s,origin=CONFIRMED[s]['origin'],operator=m['geology']['motion'],
        q=digest(land,ocean),maxDifference=float(np.max(abs(old-land))),
        oldZones=len(m['centres']),oldActive=int(before.sum()),newActive=int(after.sum()),newZones=n,
        falseSites=int(bad.sum()),newSites=int(gain.sum()),noOcean=int((donor==0).sum()),
        incorrectKg=float(x['meltDebit'][bad].sum()*p.area),ghosts=ghosts,partial=partial,
        splits=diff,largest=largest,minActiveKgM2=float(new[after].min()),
        otherChangeKg=float(np.abs(x['meltDebit']-new)[after&before].sum()*p.area),
        field=digest(donor,area,new))


if __name__=='__main__':
    tests()
    p=Planet()
    d,q=map(Path,sys.argv[1:3])
    cases=tuple(map(int,sys.argv[3:])) or ALL
    print(json.dumps([audit(p,d,q,s) for s in cases],indent=1,allow_nan=False))
