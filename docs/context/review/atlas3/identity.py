"""Observable identities are references to material, motion and connected support."""
from collections import defaultdict
import numpy as np
from scipy.sparse import csr_matrix
from scipy.sparse.csgraph import connected_components
from geography import labels,LIMIT
from pin import KM,digest
from sphere import N


def split(p,old,dry,root,major,share):
    # A witness must survive on its local inherited substrate. Adjacent
    # profiles from independent reservoirs may not bridge the old component.
    i,j=p.i,p.j
    same=old[i]&old[j]&(root[i]==root[j])
    inherited=connected_components(csr_matrix((np.ones(int(same.sum())),(i[same],j[same])),
                                    shape=(N,N)),directed=False)[1]
    now=labels(dry,i,j)
    areas=np.bincount(now[dry],minlength=N)
    valid=dry & old & (root==major) & (share>.5) & (areas[now]<LIMIT)
    groups=defaultdict(dict)
    for k in np.flatnonzero(valid):
        groups[inherited[k]].setdefault(now[k],int(k))
    rows=[]
    for group,parts in groups.items():
        if len(parts)<2:
            continue
        lost=np.flatnonzero((inherited==group)&~dry)
        assert lost.size
        rows.append(dict(root=int(root[next(iter(parts.values()))]),ancestor=int(group),
            cells=list(parts.values()),anchors=[int(np.flatnonzero(now==k)[0]) for k in parts],
            lost=lost.tolist()))
    return rows


def ranges(p,z,lift,bare):
    active=(z>0)&(lift>1e-12)
    ids=labels(active,p.i,p.j)
    rows=[]
    mask=np.zeros(N,bool)
    for code in np.unique(ids[active]):
        cells=np.flatnonzero(ids==code)
        if len(cells)<2:
            continue
        peak=int(cells[z[cells].argmax()])
        edge=np.setdiff1d(p.neighbors[cells],cells)
        if not len(edge):
            continue
        rim=z[edge].mean()
        rise=z[peak]-rim
        control=bare[peak]-bare[edge].mean()
        if rise<=max(control,0) or z[peak]<z[p.neighbors[peak]].max():
            continue
        mask[cells]=True
        rows.append(dict(peak=peak,cells=cells.tolist(),areaKm2=p.area*len(cells)/1e6,
            reliefKm=float(KM*rise),controlKm=float(KM*control),upliftKm=float(lift[peak]*KM)))
    return rows,mask


def evidence(p,x):
    z=x['z']
    old=x['quiet'].ravel()>0
    families=split(p,old,z>0,*(x[k].ravel() for k in ('roots','major','share')))
    for row in families:
        k=row['lost']
        row['lossAtMovement']=int((x['moved'].ravel()[k]<=0).sum())
        row['lossBeforeAbrasion']=int((x['before'].ravel()[k]<=0).sum())
        row['exposedWithNoStrain']=int((x['reliefOnly'].ravel()[k]>0).sum())
    # Remove just the compressive support, holding W, advected stock per
    # column, magmatic source and measured abrasion fixed.
    from geology import solve
    free=x['bed']+x['igneous']+x['abrasion']
    bare=solve(free.ravel(),np.maximum(-z,0).mean())[0]
    systems,h=ranges(p,z,x['uplift'].ravel(),bare)
    # Lossless piecewise-constant provenance on each 8x8 tile, addressed
    # by floor(vertex/64). The child may vary in height, not ancestry.
    ids=x['fineIds']
    fields=['major','share','parent','roots','owners','q','uplift','igneous','abrasion']
    inherited=[x[k].ravel()[ids] for k in fields]
    for v in inherited:
        child=np.broadcast_to(v[:,None],(len(v),64))
        assert np.allclose(child.mean(1),v,rtol=1e-13,atol=1e-14)
    assert np.allclose(x['fineZ'].mean((1,2)),z[ids])
    return dict(mountains=systems,families=families,regional=dict(fields=fields,parents=len(ids),
        carrier=digest(ids,x['fineZ'],*inherited),areaM2=p.area*len(ids))),h


def controls(p):
    z=np.zeros(N,bool)
    a=64*256
    z[a:a+3]=True
    dry=z.copy()
    dry[a+1]=False
    r=np.arange(N)
    r[a:a+3]=a
    share=np.ones(N)
    assert split(p,z,dry,r,r,share)
    k=r.copy()
    k[a+2]=a+2
    assert not split(p,z,dry,k,k,share) and not split(p,z,dry,r,k,share)
    assert not split(p,z,z,r,r,share) and not split(p,dry,dry,r,r,share)
    peak=z*.01
    assert ranges(p,peak,peak,peak*0)[0] and not ranges(p,peak,peak,peak)[0]
    assert not ranges(p,peak,peak*0,peak)[0]
    return dict(drownedBridge=True,neighborFalse=True,independentIslandsExcluded=True,
                retainedReliefExcluded=True,noUpliftExcluded=True)
