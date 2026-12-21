"""Trace material plus a separating mechanism. Distance is a diagnostic only."""
from collections import defaultdict, deque
from heapq import heappush, heappop

import numpy as np
from scipy.sparse import csr_matrix
from scipy.sparse.csgraph import connected_components

from settings import VERSION
from sphere import N, arc
from pin import KM
from geography import continents, labels, LIMIT
from geology import BETA, REFERENCE, plates, face_axes, transfer, solve
from identity import split
from heritage import free
from seeds import inputs


def bottlenecks(p, sources, mask, h, terminal, key):
    """Widest submerged paths without mainland shortcuts or an intervening third body."""
    height = {}
    back = {}
    queue = []
    for u in sources:
        height[u] = np.inf
        back[u] = None
        heappush(queue,(-np.inf,int(u)))
    reached = {}
    while queue:
        val,u = heappop(queue)
        if -val < height[u]:
            continue
        if terminal[u]>=0 and terminal[u]!=key:
            if terminal[u] not in reached and terminal[u]>key:
                path = [u]
                while back[path[-1]] is not None:
                    path.append(back[path[-1]])
                reached[int(terminal[u])] = (-val,path[::-1])
            continue
        for v in p.neighbors[u]:
            if not mask[v]:
                continue
            bound = min(-val,h[v]) if terminal[v]<0 else -val
            if bound>height.get(v,-np.inf):
                height[v]=bound
                back[v]=u
                heappush(queue,(-bound,int(v)))
    return reached


def stable_pieces(p,root,major,share):
    stable = (root==major)&(share>.5)
    valid = stable[p.i]&stable[p.j]&(root[p.i]==root[p.j])
    graph = csr_matrix((np.ones(valid.sum()),(p.i[valid],p.j[valid])),shape=(N,N))
    return stable,connected_components(graph,directed=False)[1]


def local_pass(p, cells, mask, h, terminal, key, other, threshold, dry):
    """Shortest path over the highest supported sill. Do not select by distance.
    Check whether it is part of an isolated two-branch merger, or spills into
    a third body or an independent source at or above the same elevation.
    """
    sources = cells[terminal[cells]==key].tolist()
    todo=deque(sources)
    prev=dict.fromkeys(sources)
    path=None
    spill=False
    while todo:
        a=todo.popleft()
        for v in p.neighbors[a]:
            v=int(v)
            if v in prev or h[v]<threshold:
                continue
            if dry[v] and terminal[v]!=key and terminal[v]!=other:
                spill=True
            if not mask[v]:
                spill=True
                continue
            if dry[v] and terminal[v]!=key and terminal[v]!=other:
                continue
            prev[v]=a
            todo.append(v)
            if path is None and terminal[v]==other:
                path=[v]
                while prev[path[-1]] is not None:
                    path.append(prev[path[-1]])
                path.reverse()
    assert path and len(path)>=3
    return path,spill


def submarine(p,fields,land,area,anchors):
    """B. Test differential subsidence of an actual shared saddle at fixed free datum."""
    x = fields
    z = x['z']
    r = x['roots']
    stable,pieces = stable_pieces(p,r,x['major'],x['share'])
    dry = z>0
    islands = dry&(area[land]<LIMIT)
    terminal = np.where(islands,anchors[land],-1)
    # Free height minus the *same* loaded level. Excludes remote water-level drift.
    h = np.where(dry,z,z*(1-BETA))
    up = np.minimum(x['uplift'],0.)
    lifted = h-up
    hits = []
    negative = defaultdict(int)
    examples = []
    for c in np.unique(pieces[islands&stable]):
        mask = (pieces==c)&(~dry|islands)
        tips = np.flatnonzero(islands&mask)
        if np.unique(terminal[tips]).size<2:
            continue
        substrate = int(r[tips[0]])
        assert np.all(r[mask]==substrate)
        for key in np.unique(terminal[tips]):
            seeds=tips[terminal[tips]==key]
            known=bottlenecks(p,seeds,mask,h,terminal,key)
            control=bottlenecks(p,seeds,mask,lifted,terminal,key)
            assert known.keys()==control.keys()
            for other,(actual,path) in known.items():
                target,counter = control[other]
                endpoints=[int(key),other]
                assert actual<=0 and target>=actual-1e-13
                large = all(area[land[u]]>=7 for u in endpoints)
                # The best supported ridge actually has to change its connectivity
                # at a level between the two sills when the opening term is removed.
                if target-actual<=1.e-12:
                    negative['sameRootNoSaddleResponse']+=1
                    if large:
                        negative['includingLarge']+=1
                        examples.append(dict(root=substrate,anchors=endpoints,sillKm=actual*KM/(1-BETA)))
                    continue
                counter,spill=local_pass(p,tips,mask,lifted,terminal,key,other,target,dry)
                section = np.asarray(counter[1:-1],dtype=int)
                gate = section[h[section]<target-1.e-12]
                assert len(gate) and np.all(up[gate]<0) and np.all(z[gate]<=0)
                assert np.all(h[section]-up[section]>=target-1.e-12)
                if spill:
                    negative['outsideSpill']+=1
                assert np.all([b in p.neighbors[a] for a,b in zip(counter,counter[1:])])
                # Keep the actual pair of local fragments even in a mixed body.
                cells = [counter[0],counter[-1]]
                w = p.xyz[counter]
                measure = float(arc(w[:-1],w[1:]).sum()/1000)
                event = dict(id=f'B/{substrate}/{c}/{key}/{other}',root=substrate,anchors=endpoints,
                    cells=cells,gate=gate.tolist(),path=counter,observedPath=path,localMerger=not spill,
                    measuredSillKm=float(actual*KM/(1-BETA)),freeDeltaKm=float((target-actual)*KM),
                    lengthKm=measure,minPrimaryFraction=float(x['share'][counter].min()),
                    formerWater=bool(np.all(x['quiet'][gate]<=0)),largeParents=bool(large))
                hits.append(event)
    return hits,dict(negative),examples


def discharge(p,surface,rows):
    """A. Diagnose the lost substrate with just its own plate velocity everywhere."""
    x = surface.fields
    inp = inputs(surface.proof['seed'])
    W = surface.proof['W']
    owners,omega = plates(p,inp['motion'])
    rigid = {}
    for row in rows:
        k = np.array(row['lost'])
        ids = np.unique(owners[k])
        for owner in ids:
            if owner not in rigid:
                m,div,*_ = transfer(p,face_axes(p),owners,np.broadcast_to(omega[owner],omega.shape))
                assert np.max(abs(div))<1e-12
                u = free(m@surface.initial)-REFERENCE/KM
                rigid[owner] = solve(u,W)[0],u
        still = x['quiet'][k]
        original = free(surface.initial)[k]-REFERENCE/KM
        observed = free(surface.motion@surface.initial)[k]-REFERENCE/KM
        rigid_z = np.array([rigid[owners[v]][0][v] for v in k])
        same = np.array([rigid[owners[v]][1][v] for v in k])
        assert (still>0).all() and (x['z'][k]<=0).all()
        row.update(id=f"A/{row['root']}/{row['ancestor']}",quietKm=(still*KM).tolist(),
                   movedKm=(x['moved'][k]*KM).tolist(),rigidKm=(rigid_z*KM).tolist(),
                   finalKm=(x['z'][k]*KM).tolist(),rigidLevelLossKm=((original-same)*KM).tolist(),
                   relativeMotionKm=((observed-same)*KM).tolist(),
                   plateIds=ids.tolist(),distinguished=bool(np.any(observed<same-1e-12)),
                   rigidAlsoWet=bool((rigid_z<=0).all()))


def mountain_systems(p,x,gap):
    """Only contiguous load of a common plate pair can define one origin."""
    lift = x['uplift']
    z = x['z']
    owners = x['owners']
    pair = np.full(N,-1,dtype=np.int64)
    intensity = np.zeros(N)
    for k in np.flatnonzero(gap<-1e-12):
        i,j = p.i[k],p.j[k]
        a,b = sorted((int(owners[i]),int(owners[j])))
        assert a!=b
        force = -gap[k]*p.length[k]
        for cell in (i,j):
            if force>intensity[cell]:
                pair[cell]=a*N+b
                intensity[cell]=force
    active = (lift>1e-12)&(z>0)&(pair>=0)
    edges = active[p.i]&active[p.j]&(pair[p.i]==pair[p.j])
    g = csr_matrix((np.ones(edges.sum()),(p.i[edges],p.j[edges])),shape=(N,N))
    groups = connected_components(g,directed=False)[1]
    result = []
    for group in np.unique(groups[active]):
        ids = np.flatnonzero(groups==group)
        if len(ids)<2:
            continue
        peak = int(ids[z[ids].argmax()])
        edge = np.setdiff1d(p.neighbors[ids],ids)
        if len(edge)==0 or z[peak]<z[p.neighbors[peak]].max():
            continue
        def rise(v):
            return float((v[peak]-v[edge].mean())*KM)
        # Compare with no positive strain and with the local rim at a common datum.
        observed = rise(z)
        base = rise(x['noCompression'])
        raw = float((lift[peak]-np.maximum(lift[edge],0).mean())*KM)
        if observed<=max(base,0) or raw<=1e-12:
            continue
        a,b=divmod(int(pair[peak]),N)
        result.append(dict(id=f'range/{a}/{b}/{peak}',plates=[a,b],cells=ids.tolist(),peak=peak,
            peakKm=float(z[peak]*KM),areaKm2=float(p.area*len(ids)/1e6),upliftKm=float(lift[peak]*KM),
            relativeKm=observed,withoutCompressionKm=base,freeContrastKm=raw,
            withoutSupplyKm=rise(x['moved']),initialKm=rise(x['quiet'])))
    return result


def support(p,s):
    x = s.fields
    z = x['z']
    dry = z>0
    mains,land,area = continents(z,x['q'],p.i,p.j)
    anchors = np.full(N,N)
    np.minimum.at(anchors,land[dry],np.flatnonzero(dry))
    for k in mains:
        k['supported'] = 2*k['largestContinentalPatchCells']>=k['landCells']
    A=split(p,x['quiet']>0,dry,x['roots'],x['major'],x['share'])
    discharge(p,s,A)
    B,n,examples = submarine(p,x,land,area,anchors)
    rows=[]
    for group in np.flatnonzero((area>0)&(area<LIMIT)):
        ids = np.flatnonzero(land==group)
        # Exact primary-fraction accounting; include all source parcels, not only local winners.
        w = np.asarray(s.motion[ids].sum(0)).ravel()*s.initial[:,7::2].sum(1)
        mass = np.bincount(x['roots'],weights=w,minlength=N)
        total = s.final[ids,7::2].sum()
        igneous = s.magma[ids,7::2].sum()/total
        assert np.isclose(mass.sum()/total+igneous,1,rtol=0,atol=1.e-12)
        coast = (land[p.i]==group)^(land[p.j]==group)
        perimeter = float(p.length[coast].sum()/1000)
        rows.append(dict(anchor=int(ids[0]),cells=len(ids),areaKm2=p.area*len(ids)/1e6,
            perimeterKm=perimeter,compactness=float(4*np.pi*len(ids)*p.area/1e6/perimeter**2),
            contributions={str(k):float(mass[k]/total) for k in np.flatnonzero(mass)},melt=float(igneous)))
    return dict(seed=s.proof['seed'],source=s.proof['source'],z=s.proof['z'],continents=mains,
                A=A,B=B,rejected=n,largeWithoutSaddle=examples,islands=rows,
                mountains=mountain_systems(p,x,s.contact['gap']))
