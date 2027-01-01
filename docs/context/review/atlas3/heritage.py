"""Finite inventory. Generate the nucleation field and parent forest on the sphere."""
from pathlib import Path
import json
import numpy as np
from scipy.sparse import csr_matrix,diags
from scipy.sparse.linalg import expm_multiply
from pin import DAY,KM,SHAPE,digest
from geology import (drivers,plates,face_axes,transfer,origin,solve,
                     RHO,N,REFERENCE,digest as sha)
from geology_check import jumps
from vertical import G

HERE=Path(__file__).resolve().parent
LAB='worldgen-v1-06a2m-atlas-3'


def birth(p,d,i):
    from geology import LINEAGE
    proof=LINEAGE[i]['checks']
    seed=proof['seed']
    # Unordered library for a paired, fixed-stock intervention.
    origin(d,i)  # authenticate inherited bytes; discard all locations and slip
    with np.load(d/f'{seed}-origin.npz') as data:
        layer,codes=data['layer'],data['codes']
    def draw(k):
        return np.random.Generator(np.random.PCG64(int(proof['addresses'][k],16))).normal(size=N)
    # Finite-volume heat diffusion. Lengths in units of sqrt(area).
    g=csr_matrix((p.length/p.distance,(p.i,p.j)),shape=(N,N))
    g+=g.T
    lap=g-diags(g.sum(1).A1)
    assert np.max(abs(lap@np.ones(N)))<1e-13
    field=expm_multiply(lap*(proof['scale']**2/8),draw('nucleation'))
    order=field.argsort(kind='stable')
    ocean=np.zeros(N,bool)
    ocean[order[:np.sum(codes=='A1')]]=True
    potential=np.where(ocean,-field,field)
    ix=np.arange(N)
    parent=ix.copy()
    for neighbor in p.neighbors.T:
        move=(ocean==ocean[neighbor])&(potential[neighbor]>potential[parent])
        parent[move]=neighbor[move]
    roots=parent.copy()
    while np.any(roots[roots]!=roots):
        roots=roots[roots]
    assert np.all((parent==ix)|(potential[parent]>potential))
    assert np.all((parent==ix)|(p.neighbors==parent[:,None]).any(axis=1))
    # Allocate intact joint profiles by common and local draws. No surface mask.
    rank=draw('parent')[roots]+draw('local')
    slots=np.empty(N,int)
    for k in (False,True):
        ids=np.flatnonzero(ocean==k)
        src=np.flatnonzero((codes=='A1')==k)
        # Lexical tie breaks depend only on material, never old coordinates.
        a=layer[src]
        j=np.lexsort((*a.T,codes[src],a[:,::2].sum(1)))
        slots[ids[rank[ids].argsort(kind='stable')]]=src[j]
    assert np.array_equal(np.sort(slots),ix)
    assert np.array_equal(codes[slots]=='A1',ocean)
    return layer[slots],(~ocean).astype(float),parent,roots,field


def free(a):
    return (a[:,::2]-a[:,1::2]/RHO).sum(1)/KM


def wind(p,w):
    x=np.rint(255*(.5+np.arctan2(p.xyz[:,1],p.xyz[:,0])/(2*np.pi))).astype(int)
    y=np.rint(127*(.5-p.lat/np.pi)).astype(int)
    u,v,s=[np.array(w[k+'Values'])[x+256*y] for k in ('x','y','magnitude')]
    return (u[:,None]*p.east+v[:,None]*p.south)*(5*s/np.hypot(u,v))[:,None]


def abrade(p,z,layers,air):
    # Upper-bound wind work over one prescribed season. Mobile veneer only.
    ix,jx=np.r_[p.i,p.j],np.r_[p.j,p.i]
    mask=(z[ix]<0)&(z[jx]>0)
    sea,coast=ix[mask],jx[mask]
    normal=p.xyz[coast]-p.xyz[sea]
    normal/=np.linalg.norm(normal,axis=1)[:,None]
    u=np.maximum(0,(air[sea]*normal).sum(1))
    weights=u**3
    denom=np.bincount(sea,weights,minlength=N)
    share=weights/np.maximum(denom[sea],1e-30)
    # Wind stress power, distributed between receiving faces of a wet cell.
    joule=1.225*.0012*weights*share*90*DAY
    available=layers[:,:6:2].sum(1)
    stock=layers[:,1:6:2].sum(1)*1e6
    height=(z[coast]-z[sea])*KM*1000
    kg=joule/(G*height)
    requested=np.bincount(coast,kg,minlength=N)
    ratio=np.divide(kg,np.maximum(stock,requested)[coast],out=np.zeros_like(kg),
                    where=stock[coast]>0)
    removed=np.bincount(coast,ratio,minlength=N)
    assert removed.max()<=1+1e-12 and np.allclose(stock[available==0],0)
    matrix=csr_matrix((ratio,(sea,coast)),shape=(N,N))+diags(np.maximum(0,1-removed))
    out=layers.copy()
    out[:,:6]=matrix@layers[:,:6]
    assert np.max(abs(matrix.sum(axis=0).A1-1))<1e-12
    return out,matrix,float((removed@stock)*p.area)


def build(p,d,i,diagnose=False):
    from geology import KEYS
    seed=KEYS[i]['seed']
    raw=drivers(i)
    W=raw['W']['equivalentDepth']
    a,q,parent,roots,field=birth(p,d,i)
    owners,omega=plates(p,raw['motion'])
    axes=face_axes(p)
    mat,strain,gap,shear,cfl=transfer(p,axes,owners,omega)
    compressed=mat@a
    mix=(mat@q)/(1+strain)
    stockError=float((abs(compressed.sum(0)-a.sum(0))/a.sum(0)).max())
    assert stockError<1e-10
    # Maximal syn-extension replacement by mantle melt. Only igneous
    # layers of the oceanic reference column. No sediment or water created.
    supply=np.where(strain < -1e-12,-strain,0)*(1-mix.clip(0,1))
    magma=supply[:,None]*a[q==0].mean(0)
    magma[:,:6]=0
    pre=compressed+magma
    unloaded=free(pre)-REFERENCE/KM
    before,level=solve(unloaded,W)
    w=json.loads((d/f'causal-slip/i/{seed}-natural.json').read_bytes())['fields']['prevailingWindField']
    final,transport,mass=abrade(p,before,pre,wind(p,w))
    z,level=solve(free(final)-REFERENCE/KM,W)
    bound=np.maximum(1,a.sum(0))
    err=float((abs(final.sum(0)-a.sum(0)-magma.sum(0))/bound).max())
    assert err<1e-10 and final.min()>=0 and np.isfinite(final).all()
    # Sparse provenance for all six layers through both transfers.
    inherit=csr_matrix((np.ones(N),(np.arange(N),roots)),shape=(N,N))
    errors=[]
    for move,indices in ((mat,slice(6,12)),(transport@mat,slice(0,6))):
        for j in range(indices.start,indices.stop):
            original=inherit.T@a[:,j]
            after=(move@diags(a[:,j])@inherit).sum(0).A1
            errors.append(float(np.max(abs(original-after)/np.maximum(original,1))))
    assert max(errors)<1e-10
    mantleKg=float(magma[:,1::2].sum()*1e6*p.area)
    capacity=free(compressed)/(1+strain)
    bed=capacity-REFERENCE/KM
    uplift=capacity*strain
    abrasion=free(final)-free(pre)
    igneous=free(magma)
    assert np.max(abs(bed+uplift+igneous+abrasion-free(final)+REFERENCE/KM))<1e-12
    rootMass=mat@diags(a[:,7::2].sum(1))@inherit
    major=np.asarray(rootMass.argmax(axis=1)).ravel()
    share=rootMass.max(axis=1).toarray().ravel()/rootMass.sum(axis=1).A1
    proof=dict(seed=seed,W=W,levelV=level,waterErrorV=float(np.maximum(-z,0).mean()-W),
        source=digest(parent,roots,a,field),parents=digest(parent),material=digest(a),
        roots=len(np.unique(roots)),rootRelativeError=max(errors),igneousKg=mantleKg,
        erodedKg=mass,stockError=stockError,finalError=err,cfl=cfl,
        motion=raw['digest'],z=sha(z.astype('<f8')),finalStock=digest(final),
        external=magma.sum(0).tolist(),initial=a.sum(0).tolist(),end=final.sum(0).tolist(),
        transfer=digest(mat.indptr,mat.indices,mat.data,transport.indptr,transport.indices,transport.data))
    zquiet=solve(free(a)-REFERENCE/KM,W)[0]
    zmove=solve(free(compressed)-REFERENCE/KM,W)[0]
    fields=dict(z=z,bed=bed,q=mix.clip(0,1),owners=owners,uplift=uplift,igneous=igneous,
        abrasion=abrasion,parent=parent,roots=roots,major=major,share=share,quiet=zquiet,
        moved=zmove,before=before,reliefOnly=solve(bed,W)[0])
    if diagnose:
        return fields,proof,(a,q,mat,transport,pre)
    return dict(report=proof,**{k:v.reshape(SHAPE) for k,v in fields.items()})
