"""Atlas-2 isolated maritime survey. No legacy features, seed selection or export."""
from pathlib import Path
import json
import subprocess
from hashlib import sha256
import numpy as np
from scipy.sparse import csr_matrix
from scipy.sparse.csgraph import dijkstra
from sphere import arc, xyz, N
from geography import continents, labels, LIMIT
from pin import DX, KM, SHAPE

STEP = DX / 1000
REACH = .13 * min(SHAPE) * STEP


def relief(p, z, reg):
    """Connected positive deformation, witnessed emergent peak at fixed datum."""
    lift, bed, owners = (reg[k].ravel() for k in ('uplift', 'bed', 'owners'))
    dry = z > 0
    level = (bed + lift - z)[dry]
    if len(level) and np.ptp(level) > 1e-10:
        raise ValueError('inconsistent freeboard')
    rising = dry & (lift > 1e-12)
    high = rising & (z >= z[p.neighbors].max(axis=1)) & (lift >= z)
    groups = labels(rising, p.i, p.j)
    mask = np.zeros(N, bool)
    rows = []
    for group in np.unique(groups[high]):
        cells = np.flatnonzero(groups == group)
        peaks = cells[high[cells]]
        summit = int(peaks[np.argmax(z[peaks])])
        mask[cells] = True
        rows.append(dict(summit=summit, peakKm=float(z[summit]*KM),
                         upliftKm=float(lift[summit]*KM), cells=cells.tolist(),
                         owners=np.unique(owners[cells]).tolist()))
    return rows, mask


def platforms(p, z, land, area, parents):
    """Emergence tree below present sea. Equal-height joins are simultaneous."""
    # Virtual lowering only. Never assign kinship from proximity or plate id.
    root = np.arange(N)
    anchors = np.full(N, N)
    np.minimum.at(anchors, land[z > 0], np.flatnonzero(z > 0))
    root[z > 0] = anchors[land[z > 0]]
    mainland = set(anchors[area >= LIMIT])
    families = {int(anchors[k]): [int(anchors[k])] for k in parents}
    def find(i):
        while root[i] != i:
            root[i] = root[root[i]]
            i = root[i]
        return int(i)
    active = z > 0
    wet = np.flatnonzero(~active)
    order = wet[np.argsort(-z[wet], kind='stable')]
    rows = []
    for cells in np.split(order, np.flatnonzero(np.diff(z[order])) + 1):
        if not families or not len(cells):
            break
        active[cells] = True
        joining = {}
        for cell in cells:
            for n in p.neighbors[cell]:
                if not active[n]:
                    continue
                a, b = find(cell), find(n)
                if a == b:
                    continue
                if b in mainland:
                    a, b = b, a
                root[b] = a
                if b in families:
                    joining.setdefault(b, int(cell))
        # Keep distinct groups when multiple saddles hit a mainland at once.
        for b, cell in joining.items():
            group = families.pop(b)
            a = find(b)
            if a not in mainland:
                families.setdefault(a, []).extend(group)
            elif len(group) >= 2:
                rows.append(dict(parentAnchors=sorted(group), mainlandJoinKm=float(z[cell]*KM),
                                 joinCell=cell))
    return rows


def coast(p, z, wet, reg, land, area):
    ids, fine = reg['ids'], reg['z']
    if (fine.shape != (len(ids), 8, 8) or np.unique(ids).size != len(ids)
            or not np.isfinite(fine).all() or reg['area'] != p.area/64
            or not np.all((fine > 0) == (z[ids,None,None] > 0))
            or not np.allclose(fine.mean((1,2)), z[ids], atol=1e-15, rtol=1e-12)):
        raise ValueError('regional support')
    rank = np.full(N, -1, np.int32)
    rank[ids] = np.arange(len(ids))
    seaCells = z <= 0
    if np.any((rank < 0) & (seaCells[:,None] != seaCells[p.neighbors]).any(axis=1)):
        raise ValueError('missing coastal support')
    ocean = labels(seaCells, p.i, p.j)
    groups, counts = np.unique(ocean[seaCells], return_counts=True)
    sea = int(groups[counts.argmax()]) if len(groups) else -1
    marine = ocean == sea
    # Mixed graph uses one vertex per uncovered parent and 64 per covered
    # parent. Fine-to-coarse transitions are actual shared faces.
    coarse = np.flatnonzero(marine & (rank < 0))
    covered = ids[marine[ids]]
    keys = (covered[:,None]*64 + np.arange(64)).ravel()
    parent = np.r_[coarse, keys//64]
    tokens = np.r_[-1-coarse, keys]
    start = np.full(N, -1, np.int32)
    start[coarse] = np.arange(len(coarse))
    start[covered] = len(coarse) + 64*np.arange(len(covered))
    def locate(vertex):
        k = vertex//64
        return start[k] + np.where(rank[k] >= 0, vertex%64, 0)
    points = np.vstack((p.xyz[coarse], xyz(keys//64%256+(keys%8-3.5)/8,
                                        keys//64//256+(keys%64//8-3.5)/8))) if len(keys) else p.xyz[coarse]
    nb = reg['neighbors'][rank[covered]].reshape(-1,4)
    a = np.repeat(np.arange(len(coarse),len(parent)), 4)
    b = locate(nb.ravel())
    valid = marine[nb.ravel()//64] & ((a < b) | (b < len(coarse)))
    macro = (start[p.i]>=0)&(start[p.j]>=0)&(rank[p.i]<0)&(rank[p.j]<0)
    pairs = np.unique(p.i[macro]*N+p.j[macro])
    i = np.r_[a[valid], start[pairs//N]]
    j = np.r_[b[valid], start[pairs%N]]
    # At a chart corner two independent fine faces can address the same
    # coarse neighbour. Their centre distance is a single move, not a sum.
    if len(parent):
        pairs = np.unique(i.astype(np.int64)*len(parent) + j)
        i,j = np.divmod(pairs,len(parent))
    km = arc(points[i],points[j])/1000
    graph = csr_matrix((km,(i,j)),shape=(len(parent),)*2)
    graph = graph + graph.T
    assert (km>0).all() and graph.nnz == 2*len(i)
    # A partial lake has unresolved shore. Do not infer a dry approach
    # through its parent or use any lake as a marine transport vertex.
    u, direction = np.nonzero((z[nb//64]>0)&(wet[nb//64]==0))
    shore = nb[u,direction]
    source = keys[u]
    assert np.all((reg['neighbors'][rank[shore//64],shore%64//8,shore%8] == source[:,None]).any(axis=1))
    body = land[shore//64]
    contacts = {}
    for group in np.unique(body):
        where = np.flatnonzero(body == group)
        # One real port per body. Rank the local terrestrial approach by slope.
        h = fine[rank[shore[where]//64],shore[where]%64//8,shore[where]%8]
        k = where[np.lexsort((source[where],h))[0]]
        contacts[int(group)] = dict(land=int(shore[k]), water=int(source[k]), edges=len(where))
    water = [dict(anchor=int(np.flatnonzero(ocean==k)[0]), cells=int(n),
                  km2=float(n*p.area/1e6), open=bool(k==sea)) for k,n in zip(groups,counts)]
    ports, islands = [], []
    for group in np.flatnonzero(area):
        cells = np.flatnonzero(land==group)
        port = contacts.get(group)
        row = dict(anchor=int(cells[0]), cells=len(cells), port=port)
        if port:
            ports.append(row)
        if area[group] < LIMIT:
            # One retained dry 8x8 parent contains an interior and a square.
            # Unresolved lacustrine supports are excluded from this witness.
            clean = cells[wet[cells]==0]
            witness = int(64*clean[0]+9) if len(clean) else None
            islands.append(dict(**row, shapeWitness=witness, areaFineCells=64*len(cells)))
    return graph, parent, tokens, start, ports, islands, water, marine


def paths(graph, requests, blocked=()):
    """Reconstruct and check every physical path, including real alternatives."""
    if len(blocked):
        graph = graph.copy()
        for v in blocked:
            graph.data[graph.indptr[v]:graph.indptr[v+1]] = 0
        graph.eliminate_zeros()
    result = {}
    for u in sorted(set(a for a,b in requests)):
        dist, pred = dijkstra(graph, indices=u, return_predecessors=True)
        for a,b in requests:
            if a != u:
                continue
            if not np.isfinite(dist[b]):
                result[a,b] = (None, [])
                continue
            line = [b]
            while line[-1] != u:
                line.append(int(pred[line[-1]]))
                assert line[-1] >= 0
            line.reverse()
            assert not set(blocked).intersection(line)
            steps = np.asarray(graph[line[:-1],line[1:]]).ravel()
            assert np.all(steps>0) and np.isclose(steps.sum(),dist[b])
            result[a,b] = float(dist[b]),line
    return result


def sections(p, marine, wet, active, contacts, land, area, families):
    # Cardinal transects, continuing straight through chart folds. Keep the
    # shortest crossed aperture for a bank pair. Record exact blocked support.
    byPair = {}
    anchors = {land[v['anchor']]:v['anchor'] for v in contacts}
    family = {land[k]:i for i,f in enumerate(families) for k in f['parentAnchors']}
    limit = REACH
    def bank(cell, d):
        line = []
        while marine[cell]:
            if len(line)>32:
                return None
            line.append(cell)
            n = p.neighbors[cell,d]
            if d >= 2 and n//256 == cell//256:
                d ^= 1
            cell = n
        if wet[cell]>0 or land[cell] not in anchors:
            return None
        return line, int(cell)
    for cell in active:
        for d in (0,2):
            left, right = bank(cell,d), bank(cell,d+1)
            if left is None or right is None:
                continue
            x, a = left
            y, b = right
            pair = tuple(sorted((land[a],land[b])))
            u,v = pair
            if u == v:
                if area[u] < LIMIT:
                    continue
            elif not ((u in family and (area[v]>=LIMIT or family[u]==family.get(v))) or
                      (v in family and area[u]>=LIMIT)):
                continue
            strip = x[::-1] + y[1:]
            if len(strip) != len(set(strip)):
                continue
            vertices = p.xyz[[a]+strip+[b]]
            steps = arc(vertices[:-1], vertices[1:])/1000
            span = float(steps.sum())
            if span > limit:
                continue
            width = float(span - .5*(steps[0]+steps[-1]))
            row = (width,a,b,strip,[anchors[u],anchors[v]])
            if pair not in byPair or row[:3]<byPair[pair][:3]:
                byPair[pair] = row
    return sorted(byPair.values())


def geometry(tokens, line):
    return dict(count=len(line),digest=sha256(tokens[line].astype('<i4').tobytes()).hexdigest())


def transport(p, graph, parent, tokens, start, ports, marine, wet, land, area, families):
    # Select up to the existing ten major endpoints. Farthest-first spherical
    # dispersion within the actual mainland and platform ports.
    grouped = {a for f in families for a in f['parentAnchors']}
    candidates = [v for v in ports if v['cells']>=LIMIT or v['anchor'] in grouped]
    terminals = {}
    while candidates and len(terminals)<10:
        def score(row):
            a = row['anchor']
            return row['cells']>=LIMIT, min((np.linalg.norm(p.xyz[a]-p.xyz[b])
                for b in terminals.values()),default=0), -a
        port = max(candidates,key=score)
        candidates.remove(port)
        key = port['port']['water']
        node = int(start[key//64]+key%64)
        assert tokens[node]==key
        terminals.setdefault(node,port['anchor'])
    nodes = list(terminals)
    pairs = [(a,b) for i,a in enumerate(nodes) for b in nodes[i+1:]]
    paths0 = paths(graph,pairs)
    routes = np.zeros(N,bool)
    throats = np.zeros(N,bool)
    legs, closures, tracks = [], [], {}
    for pair,(km,line) in paths0.items():
        assert km is not None
        routes[parent[line]] = True
        tracks[pair] = set(parent[line])
        legs.append(dict(id='lane_'+str(len(legs)),terminals=tokens[list(pair)].tolist(),
                         bodies=[terminals[i] for i in pair], km=km, **geometry(tokens,line)))
    ids = {pair:row['id'] for pair,row in zip(pairs,legs)}
    tested = []
    for width,a,b,strip,banks in sections(p,marine,wet,np.flatnonzero(routes),ports,land,area,families):
        if set(parent[nodes]).intersection(strip):
            continue
        affected = [pair for pair in pairs if tracks[pair].intersection(strip)]
        blocked = np.flatnonzero(np.isin(parent,strip))
        if any(np.isin(graph.indices[graph.indptr[v]:graph.indptr[v+1]],blocked).all() for v in nodes):
            continue
        alts = paths(graph,affected,blocked)
        changes = []
        qualifying = []
        inlet = banks[0]==banks[1]
        for pair,(km,line) in alts.items():
            original = paths0[pair][0]
            assert km is None or km+1e-8 >= original
            changes.append(dict(id=ids[pair],km=km,**geometry(tokens,line)))
            if inlet:
                if km is not None or not any(terminals[v]==banks[0] for v in pair):
                    continue
            elif km is not None and km-original <= width:
                continue
            qualifying.append(pair)
        tested.append(dict(shore=[a,b],examined=len(affected),qualified=len(qualifying)))
        if not qualifying:
            continue
        pair = max(qualifying,key=lambda k: (alts[k][0] or np.inf)/paths0[k][0])
        throats[strip] = True
        closures.append(dict(id=f'passage_{a}_{b}',banks=banks,shoreCells=[a,b],
            type='coastal_inlet' if inlet else 'island_chain_lock',widthKm=width,
            restrictedCells=list(map(int,strip)),blockedVertices=len(blocked),cell=int(strip[0]),
            routeId=ids[pair],km=paths0[pair][0],blockedKm=alts[pair][0],changes=changes))
    return dict(legs=legs,closures=closures,survey=tested),routes,throats


def evaluate(transport, sea):
    receipt = subprocess.check_output(['node',str(Path(__file__).with_suffix('.cjs'))],
        input=json.dumps(dict(**transport,dxKm=float(STEP),sea=sea),allow_nan=False).encode())
    data = json.loads(receipt)
    costs = dict(data.pop('costs'))
    for leg in transport['legs']:
        leg['cost'] = costs[leg['id']]
    return data


def measure(p,z,q,wet,regional):
    if any(v.shape != SHAPE or not np.isfinite(v).all() for v in (z,q,wet)):
        raise ValueError('surface')
    z,q,wet = (v.ravel() for v in (z,q,wet))
    if ((q<0)|(q>1)|(wet<0)|(wet>1)|((z<=0)&(wet!=1))).any():
        raise ValueError('wet or continental fraction')
    bodies,land,area = continents(z,q,p.i,p.j)
    for b in bodies:
        b['supported'] = 2*b['largestContinentalPatchCells'] >= b['landCells']
        b['km2'] = float(b['landCells']*p.area/1e6)
    mountains,m = relief(p,z,regional)
    graph,parent,tokens,start,ports,islands,water,marine = coast(p,z,wet,regional,land,area)
    groups = platforms(p,z,land,area,[land[t['anchor']] for t in ports if 7<=t['cells']<LIMIT])
    network,r,c = transport(p,graph,parent,tokens,start,ports,marine,wet,land,area,groups)
    sea = next((w['anchor'] for w in water if w['open']),None)
    scoring = evaluate(network,sea)
    supported = sum(b['supported'] for b in bodies)
    tests = [('continent_count',len(bodies),2),('connected_continental_support',supported,2),
             ('mountain_system',len(mountains),1),('measured_maritime_chokepoint',len(scoring['links']),1),
             ('archipelago',len(groups),1)]
    unresolved = ['mountain_system','archipelago','measured_maritime_chokepoint']
    failed = [k for k,a,n in tests if a<n and
              (k!='connected_continental_support' or supported<len(bodies))]
    reasons = [k for k in failed if k not in unresolved]
    report = dict(criteria='geography-admission-v2 / partial Atlas-2 measurement',
        eligible=False if reasons else None,reasons=reasons,unknown=unresolved,
        experimentalFailures=failed,tests=[dict(code=k,actual=a,required=n) for k,a,n in tests],
        continents=bodies,mountains=mountains,archipelagos=groups,water=water,
        regional=dict(islands=islands,ports=ports,shaped=sum(x['shapeWitness'] is not None for x in islands),
                      landed=sum(x['shapeWitness'] is not None and x['port'] is not None for x in islands),
                      seaNodes=len(parent),seaEdges=graph.nnz//2),
        transport=network,**scoring)
    i = (z>0)&(area[land]<LIMIT)
    return report,dict(routes=r.reshape(SHAPE),mountains=m.reshape(SHAPE),
                       islands=i.reshape(SHAPE),throats=c.reshape(SHAPE))
