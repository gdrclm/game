"""Re-measure L evidence on M. Geographical gate only, no world selection."""
import json
from hashlib import sha256
from pathlib import Path
import sys

sys.path.insert(0,str(Path(__file__).resolve().parent.parent/'vertical-exchange'))

import numpy as np
from scipy.sparse import csr_matrix
from scipy.sparse.csgraph import connected_components, dijkstra


from worlds import N, EARTH

LIMIT = max(12, round(.025*N))


def labels(wet, i, j):
    valid = wet[i] & wet[j]
    g = csr_matrix((np.ones(valid.sum(), bool), (i[valid], j[valid])), shape=(wet.size,)*2)
    return connected_components(g, directed=False)[1]


def continents(z, q, i, j):
    dry = z > 0
    crust = dry & (q > .5)
    land = labels(dry, i, j)
    patch = labels(crust, i, j)
    area = np.bincount(land[dry], minlength=z.size)
    rows = []
    for k in np.flatnonzero(area >= LIMIT):
        cells = np.flatnonzero(land == k)
        subset = cells[crust[cells]]
        largest = np.bincount(patch[subset]).max(initial=0)
        rows.append(dict(anchorCell=int(cells.min()), landCells=int(area[k]),
                         continentalCells=len(subset), largestContinentalPatchCells=int(largest)))
    return sorted(rows, key=lambda x:x['anchorCell']), land, area


def drain(planet, z, down):
    # A sink or water cell has no outgoing edge. Strict descent excludes cycles.
    i, j = planet.i, planet.j
    src = np.flatnonzero(down >= 0)
    dst = down[src]
    edges = np.minimum(i,j)*N+np.maximum(i,j)
    lookup = np.minimum(src,dst)*N+np.maximum(src,dst)
    assert np.isin(lookup, edges).all()
    assert np.all((z[src] > 0) & (z[src] > z[dst]))
    order = np.argsort(edges)
    pos = order[np.searchsorted(edges[order], lookup)]
    seam = planet.seam[pos]
    new = (abs(src%256-dst%256)+abs(src//256-dst//256)) != 1
    assert np.all(seam[new])
    return dict(edges=len(src), totalKm=float(planet.distance[pos].sum()/1000),
                acrossCharts=int(seam.sum()), addedAdjacency=int(new.sum()),
                example=[[int(a),int(b)] for a,b in zip(src[new][:3],dst[new][:3])])


def network(planet, z, grid, fine):
    # Same centre-to-centre connections as stitched-water-grid, with M's
    # closed surface instead of the edge-of-map flood used by the old chart.
    from sphere import xyz
    w, h = grid['width'], grid['height']
    ox, oy = grid['originX'], grid['originY']
    assert grid['subdivision'] == 8 and w*h == fine.size
    macro = np.arange(N)
    yy, xx = np.divmod(macro, 256)
    x, y = 8*(xx-ox), 8*(yy-oy)
    inside = (x>=0)&(y>=0)&(x<w)&(y<h)
    anchor = np.where(inside, N+x+w*y, macro)
    wet = np.concatenate(((z<=0)&~inside, fine<=0))
    u, v = planet.i, planet.j
    adjacent = (abs(u%256-v%256)+abs(u//256-v//256)) == 1
    need = ~(inside[u]&inside[v]&adjacent)
    # A corner can have two faces but its centre distance enters only once.
    pairs = np.unique(np.minimum(u[need],v[need])*N + np.maximum(u[need],v[need]))
    a, b = np.divmod(pairs, N)
    nodes = np.arange(N,N+fine.size).reshape(h,w)
    i = np.concatenate((anchor[a], nodes[:-1].ravel(), nodes[:,:-1].ravel()))
    j = np.concatenate((anchor[b], nodes[1:].ravel(), nodes[:,1:].ravel()))
    coords = np.arange(fine.size)
    fx, fy = ox+coords%w/8, oy+coords//w/8
    footprint = np.concatenate((macro, (fx+.5).astype(int)+256*(fy+.5).astype(int)))
    vectors = np.vstack((planet.xyz, xyz(fx,fy)))
    assert np.allclose(vectors[anchor], planet.xyz)
    keep = wet[i]&wet[j]
    i, j = i[keep], j[keep]
    chord = np.linalg.norm(vectors[i]-vectors[j],axis=1)
    km = 2*EARTH['radiusKm']*np.arcsin(chord/2)
    assert (km>0).all()
    graph = csr_matrix((km,(i,j)),shape=(wet.size,)*2)
    graph = graph+graph.T
    assert graph.nnz == 2*i.size
    ocean = connected_components(graph,directed=False)[1]
    # Choose the largest connected water network by represented area. This is
    # a diagnostic for possible ocean landfalls, not a cut-off for valid paths.
    return graph, anchor, footprint, wet, ocean, vectors


def island_survey(reg, grid, fine, wet, ocean, sea):
    w = grid['width']
    ports = {p['islandId']:p for p in reg['waterNetwork']['landfalls']}
    shaped = landed = transit = edges = known = 0
    for island in reg['islandRecords']:
        dry = np.concatenate([np.arange(a,a+n) for a,n in island['landRuns']])
        assert dry.size == island['areaCells'] and np.all(fine[dry]>0)
        a,b = np.array(island['shoreEdges']).T
        assert np.isin(a,dry).all() and wet[N+b].all()
        assert np.all(abs(a%w-b%w)+abs(a//w-b//w)==1)
        edges += len(a)
        interior = np.isin(dry-1,dry)&np.isin(dry+1,dry)&np.isin(dry-w,dry)&np.isin(dry+w,dry)
        square = np.isin(dry+1,dry)&np.isin(dry+w,dry)&np.isin(dry+w+1,dry)
        shape = bool(dry.size>=16 and interior.any() and square.any())
        shaped += shape
        p = ports.get(island['islandId'])
        if p:
            assert ((a==p['landCell'])&(b==p['waterCell'])).any()
            known += int(ocean[N+p['waterCell']]==sea)
        if (ocean[N+b]==sea).any():
            landed += int(shape)
            transit += int(not shape)
    return dict(sourceBodies=len(reg['islandRecords']),shoreEdges=edges,shaped=shaped,
                inheritedPorts=len(ports),inheritedOnLargestSea=known,
                connectedOnLargestSea=landed,transitOnLargestSea=transit)


def routes(planet, x, graph, anchor, footprint, wet, vectors):
    # Same historical endpoints, new shortest paths in km. Keep *all* old
    # failures as evidence. Never use a bridge from an abstract ocean vertex.
    cached = {}
    def path(u,v):
        if u not in cached:
            cached[u] = dijkstra(graph,indices=u,return_predecessors=True)
        dist, pred = cached[u]
        if not np.isfinite(dist[v]): return [],None
        route = [int(v)]
        while route[-1]!=u:
            step = int(pred[route[-1]])
            assert step>=0
            route.append(step)
        route.reverse()
        assert wet[route].all()
        steps = np.asarray(graph[route[:-1],route[1:]]).ravel()
        assert np.all(steps>0) and np.isclose(steps.sum(),dist[v])
        return route,float(dist[v])
    legs = []
    for row in x['g']['marineRouteGeometry']:
        for leg in row['legs']:
            old = leg['vertices']
            assert wet[old].all()
            a,b = old[0],old[-1]
            before = np.asarray(graph[old[:-1],old[1:]]).ravel()
            assert np.all(before>0)
            line, km = path(a,b)
            assert km is not None and km<=before.sum()+1e-8
            legs.append(dict(id=row['routeId'],endpoints=[a,b],oldPathKm=float(before.sum()),newKm=km,
                             addedEdges=sum(1 for m,n in zip(line,line[1:]) if
                               abs(int(footprint[m]%256-footprint[n]%256))+
                               abs(int(footprint[m]//256-footprint[n]//256))>1),
                             vertices=len(line),digest=sha256(np.array(line,'<i4').tobytes()).hexdigest()))
    blocked = []
    links = {a['sourceReferenceId']:a['chokepointId'] for a in x['links']}
    published = {p['chokepointId'] for p in x['g']['chokepoints']}
    linked = {links[p['passageId']] for p in x['graph']['islandPassages']
              if p['passageId'] in links and links[p['passageId']] in published}
    assert linked==set(x['ad']['passages'])
    for p in x['graph']['islandPassages']:
        u,v = anchor[p['terminalCellIndices']]
        line, km = path(u,v)
        if 'restrictedVertices' in p:
            cut = np.asarray(p['restrictedVertices'])
        else:
            cut = np.flatnonzero(np.isin(footprint,p['restrictedCellIndices']))
        assert not np.isin([u,v],cut).any()
        test = graph.copy()
        for cell in cut:
            test.data[test.indptr[cell]:test.indptr[cell+1]] = 0.
        test.eliminate_zeros()
        alt = dijkstra(test,indices=u)[v]
        if km is not None:assert alt+1e-8>=km
        # Distinguish the published measured passage from whether closing
        # this particular strip still causes a strategic detour under M.
        if 'shoreVertices' in p:
            left,right = p['shoreVertices']
        else:
            left,right = anchor[p['shoreCellIndices']]
        span = float(2*EARTH['radiusKm']*np.arcsin(np.linalg.norm(vectors[left]-vectors[right])/2))
        detour = km is not None and alt>km+1e-8
        if detour:assert np.isin(line,cut).any()
        linked = links.get(p['passageId'])
        blocked.append(dict(id=p['passageId'],link=linked,terminals=[int(u),int(v)],km=km,
                            blockedKm=float(alt) if np.isfinite(alt) else None,
                            longerOrCut=bool(detour),blockedWetVertices=int(wet[cut].sum()),
                            referenceAnchorSpanKm=span,dryAtBothAnchors=bool(not (wet[left] or wet[right]))))
    # Operational witnesses over new adjacency, including the wet face
    # closest to either pole. They are transport tests, not published routes.
    u,v = planet.i, planet.j
    new = (abs(u%256-v%256)+abs(u//256-v//256)) != 1
    a,b = anchor[u],anchor[v]
    tests = []
    for mask in (new & (u//256==v//256) & (abs(u-v)==255),
                 new & (abs(u-v)!=255)):
        candidates = np.flatnonzero(mask & wet[a] & wet[b])
        if candidates.size:
            k = candidates[np.argmax(abs(vectors[a[candidates],2]))]
            i,j = int(a[k]),int(b[k])
            assert graph[i,j]>0 and graph[i,j]==graph[j,i]
            tests.append(dict(edge=[i,j],km=float(graph[i,j]),zUnit=float(vectors[i,2])))
    return dict(legs=legs,closures=blocked,waterSeams=tests)


def measure(planet,z,down,src,index):
    """Use only the inherited M surface, q, physical regional sources and actual links."""
    from pin import PAIRS
    w = PAIRS[index]['integrated']
    seed = w['seed']
    maps = json.loads((src/'i'/f'{seed}-maps.json').read_bytes())
    capture = json.loads((src/'j'/f'{seed}-capture.json').read_bytes())
    old = capture['ad']
    assert old['version']=='geography-admission-v2' and old['minimumLandCells']==LIMIT
    z = np.asarray(z).ravel()
    q = np.asarray(maps['q'])
    assert np.array_equal(z,maps['final']) and np.isfinite(z).all() and ((q>=0)&(q<=1)).all()
    i,j = planet.i,planet.j
    rect = (abs(i%256-j%256)+abs(i//256-j//256))==1
    original = continents(z,q,i[rect],j[rect])[0]
    assert old['eligible']==w['admission']['eligible'] and old['reasons']==w['admission']['reasons']
    assert original==[{k:v for k,v in x.items() if k!='meanContinentalAffinity'} for x in old['continents']]
    bodies,land,area = continents(z,q,i,j)
    for row in bodies:
        row['km2'] = float(row['landCells']*planet.area/1e6)
        row['supported'] = 2*row['largestContinentalPatchCells']>=row['landCells']
    parents = set()
    for parent in capture['graph']['islands']:
        cells = parent['cellIndices']
        assert np.all(z[cells]>0)
        key = land[cells[0]]
        if (land[cells]==key).all() and area[key]<LIMIT:
            parents.add(int(key))
    grid = capture['regionalGrid']
    reg = capture['g']['regionalArchipelago']
    assert grid==reg['grid']
    fine = np.fromfile(src/'i'/f'{seed}.f32','<f4')
    assert sha256(fine.tobytes()).hexdigest()==w['regional']['signed']
    graph,anchor,footprint,wet,ocean,vec = network(planet,z,grid,fine)
    # Attribute only genuinely wet area. A wet residual on a macro cell
    # with a dry fine anchor has no incident vertex, and remains unassigned.
    ledger = np.fromfile(src/'i'/f'{seed}.bin','<f8').reshape(-1,5)[:,0]
    assert ledger.sum()==N
    water = ledger*np.r_[z<=0,fine<=0]
    weights = np.bincount(np.r_[anchor,np.arange(N,len(ledger))],weights=water,minlength=len(ledger))
    oceanArea = np.bincount(ocean[wet],weights=weights[wet])
    unmapped = float(weights[~wet].sum())
    assert unmapped==water[:N][~wet[anchor]].sum()
    assert oceanArea.sum()+unmapped==water.sum()
    sea = oceanArea.argmax()
    islands = island_survey(reg,grid,fine,wet,ocean,sea)
    assert islands['shaped']==old['shaped']
    paths = routes(planet,capture,graph,anchor,footprint,wet,vec)
    passages = [x['link'] for x in paths['closures'] if x['link'] in old['passages']]
    assert sorted(passages)==sorted(old['passages'])
    detours = [x['link'] for x in paths['closures'] if x['link'] in old['passages'] and x['longerOrCut']]
    published = capture['g']
    assert [m['mountainSystemId'] for m in published['mountainSystems']]==old['mountains']
    assert [a['archipelagoId'] for a in published['archipelagoRegions']]==old['archipelagos']
    archipelagos = len(published['archipelagoRegions'])
    if bool(archipelagos)!=bool(len(parents)>=2 and islands['sourceBodies']):
        raise ValueError('inconsistent archipelago evidence')
    supported = sum(b['supported'] for b in bodies)
    checks = [
        ('continent_count',len(bodies),2),
        ('connected_continental_support',supported,2),
        ('mountain_system',len(capture['g']['mountainSystems']),1),
        ('measured_maritime_chokepoint',len(set(passages)),1),
        ('archipelago',archipelagos,1)]
    reasons = [key for key,actual,limit in checks if actual<limit and
               (key!='connected_continental_support' or supported<len(bodies))]
    return dict(seed=seed,control=dict(eligible=old['eligible'],reasons=old['reasons']),
                criteria='geography-admission-v2 / inherited structures, M metric',
                geographicOnly=True,eligible=not reasons,reasons=reasons,
                inheritedOwners=['mountain_system','archipelago','measured_maritime_chokepoint'],
                changedDetourCount=len(detours),strictExport=None,
                tests=[dict(code=k,actual=a,required=b) for k,a,b in checks],
                minimumLandKm2=LIMIT*planet.area/1e6,minimumShapeKm2=planet.area/4e6,
                continents=bodies,distinctParents=len(parents),regional=islands,
                measuredWaterKm2=float(oceanArea.sum()*planet.area/1e6),
                unresolvedWaterKm2=float(unmapped*planet.area/1e6),
                largestWaterKm2=float(oceanArea[sea]*planet.area/1e6),
                drainage=drain(planet,z,down.ravel()),transport=paths)


if __name__=='__main__':
    from pin import PAIRS
    from sphere import Planet
    p=Planet()
    src=Path(sys.argv[1])/'causal-slip'
    for k in sys.argv[2:]:
        idx=int(k)
        seed=PAIRS[idx]['integrated']['seed']
        z=np.array(json.loads((src/'i'/f'{seed}-maps.json').read_bytes())['final']).reshape(128,256)
        print(json.dumps(measure(p,z,p.drainage(z)[0],src,idx),allow_nan=False),flush=True)
