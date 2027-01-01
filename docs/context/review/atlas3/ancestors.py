"""Paired zero-motion, single-operator and ancestry audit."""
import sys,json
from pathlib import Path
from types import SimpleNamespace
import numpy as np
from heritage import (birth,build,drivers,origin,solve,free,KM,REFERENCE,N,
                      face_axes,plates,transfer,abrade,digest,jumps)
from geology import KEYS
from sphere import Planet,arc
from geology_check import rotation,synthetic
from geology import build as prior


def audit(p,d,i):
    g,r,(a,q,mat,surf,pre)=build(p,d,i,True)
    owners=g['owners']
    old=prior(p,d,i)
    seed=KEYS[i]['seed']
    raw=drivers(i)
    assert raw==drivers(i,True)
    assert old['report']['W']==r['W']
    olda,oldq,_=origin(d,i)
    with np.load(d/f'{seed}-origin.npz') as data:
        rawA=data['layer']
        rawQ=(data['codes']!='A1').astype(float)
    assert np.array_equal(np.unique(rawA,axis=0,return_counts=True)[1],np.unique(a,axis=0,return_counts=True)[1])
    assert np.allclose(olda.sum(0),a.sum(0),rtol=1e-11) and rawQ.sum()==q.sum()
    def quiet(x):
        return solve(free(x)-REFERENCE/KM,r['W'])[0]
    _,omega=plates(p,raw['motion'])
    axes=face_axes(p)
    rot=rotation(p,axes,owners,omega,raw['motion'])
    turn=np.array([[0,0,1],[0,1,0],[-1,0,0]])
    v=p.xyz@turn.T
    rotated=SimpleNamespace(xyz=v,i=p.i,j=p.j,neighbors=p.neighbors,length=p.length,
                            distance=arc(v[p.i],v[p.j]))
    ra,rq,rp,rr,_=birth(rotated,d,i)
    assert all(np.array_equal(x,y) for x,y in zip((ra,rq,rp,rr),(a,q,g['parent'],g['roots'])))
    rest,*_=transfer(p,axes,owners,omega*0)
    assert np.array_equal(rest@a,a)
    # A uniformly rotating planet cannot deform. Variance loss of a tracer
    # under that same transfer is numerical mixing, measured independently.
    same,div,*_=transfer(p,axes,owners,np.broadcast_to(omega[0],omega.shape))
    assert np.abs(div).max()<1e-12
    diff=1-(same@q).var()/q.var()
    assert 0<diff<1
    assert np.array_equal(abrade(p,g['before'],pre,v*0)[0],pre)
    assert np.allclose(quiet(mat@a),g['moved'])
    assert r['erodedKg']>0 and r['igneousKg']>0
    mask=(abs(p.i%256-p.j%256)+abs(p.i//256-p.j//256))>1
    assert mask.sum()==382
    cases=dict(cylinder=(quiet(rawA),rawQ),slip=(quiet(olda),oldq),
        atlas2=(old['z'].ravel(),old['q'].ravel()),sphere=(g['quiet'],q),
        moved=(g['moved'],g['q']),magma=(g['before'],g['q']),atlas3=(g['z'],g['q']))
    report={}
    for name,(z,core) in cases.items():
        report[name]=dict(joined=jumps(p,mask,z,core,owners),ordinary=jumps(p,~mask,z,core,owners),
            pairKm=float(abs(z[81]-z[174])*KM),wet=int((z<=0).sum()))
    if i==0:
        assert abs(report['atlas2']['pairKm']-7.6544)<.0001
    assert np.array_equal(birth(p,d,i)[2],g['parent'])
    # Change one actual parent inventory, recompute its footprint only.
    root=int(np.bincount(g['roots']).argmax())
    src=(g['roots']==root)
    altered=a.copy()
    altered[src,6:]*=.5
    impacted=np.any((mat@altered)!=(mat@a),axis=1)
    assert impacted.any() and np.array_equal(impacted,mat@src.astype(float)>0)
    assert not np.allclose(altered.sum(0),a.sum(0))
    restored=build(p,d,i)
    assert r==restored['report']
    return dict(seed=seed,geology=r,pairRoots=g['roots'][[81,174]].tolist(),
        rotationError=rot,identicalRotatedParents=True,rigidVarianceLoss=diff,
        intervention=dict(root=root,before=int(src.sum()),after=int(impacted.sum()),restored=True),
        jumps=report)


if __name__=='__main__':
    p=Planet()
    print(json.dumps(dict(poles=synthetic(p),
        worlds=[audit(p,Path(sys.argv[1]),i) for i in range(4)]),allow_nan=False,indent=1))
