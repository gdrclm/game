"""Reconstruct the archived groups from the two pinned UCSD grids and measure them on a sphere."""
import hashlib
import io
import json
import sys
import tarfile
from pathlib import Path

import numpy as np
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components

ROOT = Path(__file__).parent
EARTH = ROOT.parent/'earth'
LEDGER = json.loads((EARTH/'ledger.json').read_text())
R = LEDGER['radiusKm']
STEP = np.pi*R/180
HSTAR = (LEDGER['oceanKm3']/(4*np.pi*R**2))/(1-2*np.log(4/3))
assert HSTAR == LEDGER['analogues']['volumeMean']['HanalogKm']
assert hashlib.sha256((EARTH/'ledger.json').read_bytes()).hexdigest() == '8910f8b8f409a144364e0f91466a18b25e76ef6b0b2f29eb3692a8eabfc2da2d'
# Working proxy for quiet substrate. Other classes remain in the observations.
QUIET = ['A1', 'D-', 'G1', 'G2', 'H1', 'I1']


def read(folder, archive, field, dtype=float):
    raw = (folder/archive).read_bytes()
    if hashlib.sha256(raw).hexdigest() != LEDGER['archives'][archive]:
        raise ValueError('UCSD archive mismatch')
    with tarfile.open(fileobj=io.BytesIO(raw)) as tar:
        return np.loadtxt(tar.extractfile(field), dtype=dtype)


def q(x, w=None, levels=(.05, .5, .95)):
    if w is None:
        w = np.ones_like(x)
    order = np.argsort(x, kind='stable')
    cdf = np.cumsum(w[order])
    return x[order[np.searchsorted(cdf, cdf[-1]*np.array(levels))]].tolist()


def donors(ids, names, lat, lon, xyz, area, state):
    """Collapse each connected province onto transverse stations in equal-area coordinates."""
    pool = []
    for group, code in enumerate(names):
        if code not in QUIET[1:]:
            continue
        take = ids==group
        mass = area[take]
        center = np.average(xyz[:,take],axis=1,weights=mass)
        center /= np.linalg.norm(center)
        east = np.cross([0,0,1],center)
        east /= np.linalg.norm(east)
        north = np.cross(center,east)
        # Lambert azimuthal equal-area coordinates of centers about each province.
        points = xyz[:,take].T
        k = np.sqrt(2/(1+points@center/R))
        pos = np.column_stack((points@east,points@north))*k[:,None]
        plane = pos.copy()
        pos -= np.average(pos,axis=0,weights=mass)
        # Within-pixel inertia prevents singular axes in narrow and one-cell bodies.
        cov = (pos.T*mass)@pos
        local = lon[take]
        tang = np.column_stack((-np.sin(local),np.cos(local),np.zeros_like(local)))
        axis = np.stack((east,north)).T
        for direction,width in [(tang,np.cos(lat[take])),(np.cross(points/R,tang),1)]:
            p = (direction@axis)*k[:,None]-(plane*(k*k*(direction@center)/(4*R))[:,None])
            cov += (p.T*(mass*(STEP*width)**2/12))@p
        angle = .5*np.arctan2(2*cov[0,1],cov[0,0]-cov[1,1])
        x,y = (pos@np.array([[np.cos(angle),-np.sin(angle)],[np.sin(angle),np.cos(angle)]])).T
        # Distance along the principal axis, in units of meridional samples.
        band = np.floor((x-x.min())/STEP).astype(int)
        marks = []
        for slot in np.unique(band):
            sel = band==slot
            weight = np.bincount(state[take][sel],mass[sel])
            marks.append(dict(area=mass[sel].sum()/STEP**2, offset=np.average(y[sel],weights=mass[sel])/STEP,
                              profiles=[[int(i),weight[i]/weight.sum()] for i in np.flatnonzero(weight)]))
        # One meridional step per occupied band. Retain the censoring counts.
        pool.append(dict(id=int(group),code=code,area=mass.sum()/STEP**2,samples=len(mass),
                         skipped=int(band.max()+1-len(marks)),stations=marks))
    return pool


def survey(folder):
    b = read(folder,'crust1.0.tar.gz','crust1.bnds')
    rho = read(folder,'crust1.0.tar.gz','crust1.rho')
    typ = read(folder,'crust1.0-addon.tar.gz','CNtype1-1.txt',str).ravel()
    t = -np.diff(b[:,2:],axis=1)
    T = t.sum(1)
    P = (t*rho[:,2:8]).sum(1)/T
    grid = np.arange(64800).reshape(180,360)
    lat = np.deg2rad(89.5-grid.ravel()//360)
    lon = np.deg2rad(grid.ravel()%360-179.5)
    w = np.cos(lat)
    area = w*2*np.sin(np.pi/360)*STEP*R
    assert np.isclose(area.sum(),4*np.pi*R**2)
    state = np.full(len(typ),-1)
    residual = np.zeros((2,len(typ)))
    for i, code in enumerate(sorted(set(typ))):
        mask = typ==code
        cuts = q(T[mask],w[mask],(.25,.5,.75))
        state[mask] = 4*i+np.searchsorted(cuts,T[mask])
        for r, x in zip(residual,[T,P]):
            r[mask] = x[mask]-np.average(x[mask],weights=w[mask])
    for i,s in enumerate(LEDGER['states']):
        sel = state==i
        assert np.all(typ[sel]==s['type']) and sel.any()
        assert abs(np.average(T[sel],weights=w[sel])-s['T'])<1e-10
        assert abs(np.average(P[sel],weights=w[sel]*T[sel])-s['rho'])<1e-10
    ans = dict(version='inherited-bodies-lab-v1',cells=len(typ),stepKm=STEP,areaKm2=area.sum(),
               HstarKm=HSTAR,T0overH=LEDGER['T0']/HSTAR,beta=LEDGER['beta'],directions={})
    edge_sets, pairs = [], {}
    for axis in ['NS','EW']:
        def lag(k):
            if axis=='NS':
                return grid[:-k].ravel(),grid[k:].ravel()
            return grid.ravel(),np.roll(grid,-k,axis=1).ravel()
        i,j = lag(1)
        # Shared boundary length is distinct from center separation.
        length = STEP*np.cos((lat[i]+lat[j])/2) if axis=='NS' else np.full(i.size,STEP)
        edge_sets.append((i,j,length))
        same = typ[i]==typ[j]
        joint = np.zeros((144,144))
        np.add.at(joint,(state[i],state[j]),length)
        joint = joint+joint.T
        pairs[axis] = joint
        sep = np.full(i.size,STEP) if axis=='NS' else 2*R*np.arcsin(w[i]*np.sin(np.pi/360))
        def jump(eq):
            return {k:q(abs(x[i[eq]]-x[j[eq]]),length[eq]) for k,x in [('T',T),('rho',P)]}
        obs = dict(count=i.size,centerKm=q(sep,length),sameLength=np.average(same,weights=length),
                   sameArea=np.average(same,weights=area[i]+area[j]),crossKm=length[~same].sum(),
                   internal=jump(same),boundary=jump(~same))
        # Sample each row at the nearest physical target lag along its parallel.
        # Exclude pairs beyond half a circumference, and avoid reusing one
        # very short polar pair at every nominal distance.
        curve = []
        for k in range(1,61):
            if axis=='NS':
                a,c = lag(k)
                weights = np.cos((lat[a]+lat[c])/2)
                dist = k*STEP
            else:
                stride = np.rint(k/w[::360]).astype(int)
                mask = stride<=180
                lines = grid[mask]
                a = lines.ravel()
                c = (lines[:,0,None]+(np.arange(360)+stride[mask,None])%360).ravel()
                weights = w[a]
                dist = np.average(2*R*np.arcsin(w[a]*np.sin(np.pi*stride[mask].repeat(360)/360)),weights=weights)
            def corr(x,sel):
                l,h,weights2 = x[a[sel]],x[c[sel]],weights[sel]
                l = l-np.average(l,weights=weights2)
                h = h-np.average(h,weights=weights2)
                return np.sum(weights2*l*h)/np.sqrt(np.sum(weights2*l*l)*np.sum(weights2*h*h))
            inside = typ[a]==typ[c]
            curve.append(dict(km=dist, pairs=len(a),T=corr(T,slice(None)),rho=corr(P,slice(None)),
                              sameType=np.average(inside,weights=weights),
                              withinT=corr(residual[0],inside),withinRho=corr(residual[1],inside)))
        obs['firstBelowInvE'] = {key:next((row['km'] for row in curve if row[key]<=np.exp(-1)),None)
                                 for key in ['T','rho','withinT','withinRho']}
        ans['directions'][axis] = dict(**obs,curve=curve)
    ns,ew = pairs.values()
    ans['additionalEW'] = int(np.count_nonzero(np.triu((ns==0)&(ew>0))))
    ans['additionalNS'] = int(np.count_nonzero(np.triu((ns>0)&(ew==0))))
    ans['pairIds'] = [[int(a),int(c)] for a,c in zip(*np.nonzero(np.triu(ns+ew)))]
    assert abs(ans['directions']['NS']['sameLength']-LEDGER['adjacentSameType'])<1e-12
    i,j,l = (np.concatenate(e) for e in zip(*edge_sets))
    # Observed interface of A1, counted once with physical edge lengths.
    ocean = (typ[i]=='A1')^(typ[j]=='A1')
    other = np.where(typ[i]=='A1',typ[j],typ[i])
    ans['oceanContactKm'] = {code:l[ocean & (other==code)].sum() for code in sorted(set(typ))}
    ans['quietContactFraction'] = l[ocean & np.isin(other,QUIET[1:])].sum()/l[ocean].sum()
    same = typ[i]==typ[j]
    g = coo_matrix((np.ones(int(same.sum())),(i[same],j[same])),shape=(len(T),)*2)
    n, ids = connected_components(g,directed=False)
    A = np.bincount(ids,area)
    boundary = np.bincount(np.r_[ids[i[~same]],ids[j[~same]]],np.tile(l[~same],2),minlength=n)
    def by_body(x):
        return np.bincount(ids,x*area)/A
    # RMS chordal radius about 3D barycenter, independent of longitude seam.
    xyz = np.array([w*np.cos(lon),w*np.sin(lon),np.sin(lat)])*R
    delta = np.array([x-by_body(x)[ids] for x in xyz])
    rg = np.sqrt(by_body((delta**2).sum(0)))
    def scatter(x):
        return np.sqrt(by_body((x-by_body(x)[ids])**2))
    names = typ[np.unique(ids,return_index=True)[1]]
    size = np.bincount(ids)
    def stats(sel):
        return dict(n=int(sel.sum()),singles=int((size[sel]==1).sum()),areaKm2=q(A[sel]),
                    areaByArea=q(A[sel],A[sel]),radiusKm=q(rg[sel]),maxArea=A[sel].max(),
                    chordKm=np.pi*A[sel].sum()/boundary[sel].sum(),
                    stdT=q(scatter(T)[sel],A[sel]),stdRho=q(scatter(P)[sel],A[sel]),
                    compactness=q(4*np.pi*A[sel]/boundary[sel]**2))
    ans['components'] = {c:stats(names==c) for c in sorted(set(names))}
    ans['inclusions'] = stats(np.isin(names,QUIET[1:]))
    ans['all'] = stats(np.ones(n,dtype=bool))
    ans['seamLinks'] = int((typ[grid[:,0]]==typ[grid[:,-1]]).sum())
    ans['quiet'] = stats(np.isin(names,QUIET))
    ans['donors'] = donors(ids,names,lat,lon,xyz,area,state)
    a1 = typ=='A1'
    internal = a1[i]&a1[j]&(state[i]!=state[j])
    freq = np.bincount(state[a1],area[a1])/area[a1].sum()
    # Isotropic grid perimeter correction. For independent marks on a Poisson
    # Voronoi mosaic the expected unique edge length density is 2 sqrt(lambda).
    change = np.pi/4*l[internal].sum()/area[a1].sum()*STEP
    ans['a1'] = dict(changePerStep=change, siteRate=(change/(2*(1-freq@freq)))**2)
    ans['rate'] = len(ans['donors'])*STEP**2/area.sum()
    return ans


if __name__=='__main__':
    print(json.dumps(survey(Path(sys.argv[1])),indent=1,allow_nan=False))
