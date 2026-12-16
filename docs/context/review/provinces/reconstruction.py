"""K4 source-only crosswalk. No reconstructed geometry or Paths generator inputs."""
from collections import Counter
import hashlib
import json
from pathlib import Path
import sys
import tempfile
import zipfile

import numpy as np
import pygplates as pg
import shapefile
import shapely as sh

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent/'bodies'))
import spatial as s

ROWS = (7, 26, 28, 30)
DATE = 200
PREFIX = 'SM2-Merdith_et_al_1_Ga_reconstruction_v1.2.2/'
STATIC = 'shapes_static_polygons_Merdith_et_al.gpml'
ROT = '1000_0_rotfile_Merdith_et_al.rot'


def require(valid, label):
    if not valid:
        raise ValueError(label)


def digest(data):
    return hashlib.sha256(data).hexdigest()


def read(name):
    return json.loads((HERE/name).read_text())


def matches(a, b):
    return b.prov_name in (a.conjugate1, a.conjugate2)


def check_pairs(records, names, audit):
    areas = {}
    for u, v in ((7, 28), (26, 30)):
        a, b = records[u], records[v]
        require(names[a.prov_name] == names[b.prov_name] == 1, 'ambiguous name')
        require(matches(a, b) and matches(b, a), 'not reciprocal')
        pair, = [r for r in audit['reciprocal'] if r[:2] == [a.prov_name, b.prov_name]]
        areas[u], areas[v] = pair[2:]
    for u, v in ((7, 30), (26, 28)):
        require(not matches(records[u], records[v]) and not matches(records[v], records[u]),
                'control has a conjugate edge')
    return areas


def cells(folder):
    for name, sha in read('hashes.json').items():
        require(digest((folder/name).read_bytes()) == sha, name)
    audit = read('audit.json')
    db = shapefile.Reader(str(folder/'global_gprv'))
    records = db.records()
    names = Counter(r.prov_name for r in records)
    geo = [sh.geometry.shape(x.__geo_interface__) for x in db.shapes()]
    tree = sh.STRtree(geo)
    types = s.read(folder, 'crust1.0-addon.tar.gz', 'CNtype1-1.txt', str)
    areas = check_pairs(records, names, audit)
    for index in ROWS:
        record = records[index]
        require(record.crust_type == 'continental', 'not continental')
        lo, south, hi, north = geo[index].bounds
        group = []
        for y, x in zip(*np.where(np.isin(types.reshape(180, 360), s.QUIET[1:]))):
            lon, lat = int(x)-180, 89-int(y)
            if not (lo <= lon and lon+1 <= hi and south <= lat and lat+1 <= north):
                continue
            box = sh.box(lon, lat, lon+1, lat+1)
            if sh.covers(geo[index], box) and len(tree.query(box, predicate='intersects')) == 1:
                group.append((lat+.5, lon+.5))
        area = sum((np.sin(np.radians(y+.5))-np.sin(np.radians(y-.5))) *
                   np.pi/180*s.R**2/audit['cellKm2'] for y, _ in group)
        require(abs(area-areas[index]) < 1e-10 and area > 0, 'coverage')
        yield index, record, group, areas[index]


def membership(point, polygons):
    return [f for f, g in polygons if g.is_point_in_polygon(point)]


def coverage(lat, lon, polygons, feature, half=.5, depth=6):
    # A lat/lon box fits inside this cap since cos²(latitude) <= 1.
    # Refine only when a boundary (including a hole) may intersect the box.
    center = pg.PointOnSphere(lat, lon)
    if membership(center, polygons) != [feature]:
        return 'mixed'
    radius = np.radians(half*np.sqrt(2))
    nearby = [(f, g) for f, g in polygons
              if pg.GeometryOnSphere.distance(center, g, radius) is not None or f == feature]
    if not any(pg.GeometryOnSphere.distance(center, g, radius) is not None for f, g in nearby):
        return 'whole'
    if any(membership(pg.PointOnSphere(lat+y, lon+x), nearby) != [feature]
           for y in (-half, half) for x in (-half, half)):
        return 'mixed'
    if depth == 0:
        return 'unresolved'
    results = [coverage(lat+y, lon+x, nearby, feature, half/2, depth-1)
               for y in (-half/2, half/2) for x in (-half/2, half/2)]
    return 'mixed' if 'mixed' in results else 'unresolved' if 'unresolved' in results else 'whole'


def sources(folder):
    for source in read('reconstruction-inputs.json'):
        data = (folder/source['file']).read_bytes()
        if source['file'] == 'cur1':
            a = json.loads(data)
            keys = ('id','version','title','description','license','is_metadata_record','files','custom_fields')
            data = json.dumps({k: a[k] for k in keys}, ensure_ascii=False, sort_keys=True).encode()
            require(a['is_metadata_record'] and not a['files'], 'check publication access')
        require(digest(data) == source['sha256'], source['file'])


def survey(folder, root):
    features = pg.FeatureCollection(str(root/STATIC))
    valid = [(f, g) for f in features if f.is_valid_at_time(DATE) for g in f.get_geometries()]
    require(all(isinstance(g, pg.PolygonOnSphere) for f, g in valid), 'unexpected geometry')
    rotations = pg.RotationModel(str(root/ROT))
    output, ids = {}, {}
    for i, record, group, area in cells(folder):
        table = []
        for lat, lon in group:
            hits = membership(pg.PointOnSphere(lat, lon), valid)
            require(len(hits) == 1, 'missing or ambiguous centre')
            f, = hits
            pid = f.get_reconstruction_plate_id()
            require(rotations.get_rotation(DATE, pid, anchor_plate_id=0,
                    use_identity_for_missing_plate_ids=False) is not None, 'missing circuit')
            ids[str(f.get_feature_id())] = [pid, f.get_name()]
            table.append([int((89.5-lat)*360+lon+179.5), pid, coverage(lat, lon, valid, f), str(f.get_feature_id())])
        output[i] = dict(name=record.prov_name, reference=record.prov_ref, coreArea=area,
                         profiles=len(group), centers=Counter(str(r[1]) for r in table),
                         whole=Counter(str(r[1]) for r in table if r[2]=='whole'),
                         support=Counter(r[2] for r in table), rows=table)
    # Check identifiability of the source model, not relative orientation of the bodies.
    tree = rotations.get_reconstruction_tree(DATE, 0)
    chains, rigid = {}, {}
    for pid, _ in ids.values():
        edge = tree.get_edge(pid)
        chain = [pid]
        # Collapse only identity edges from the leaf, never an arbitrary common ancestor.
        support = pid
        while edge:
            if chain[-1] == support and edge.get_relative_total_rotation().represents_identity_rotation():
                support = edge.get_fixed_plate_id()
            chain.append(edge.get_fixed_plate_id())
            edge = edge.get_parent_edge()
        require(chain[-1] == 0, 'disconnected model')
        chains[pid] = chain
        rigid[pid] = support
    for region in output.values():
        region['wholeKinematicGroups'] = sorted({rigid[row[1]] for row in region['rows']
                                                 if row[2] == 'whole'})
    require(len({row[0] for region in output.values() for row in region['rows']}) ==
            sum(region['profiles'] for region in output.values()), 'duplicate profile')
    # Read the parent assigned by the model before 520 Ma. No shapes are rotated.
    older = rotations.get_reconstruction_tree(550, 0)
    parents = {pid: older.get_edge(pid).get_fixed_plate_id() for pid in (77021, 77023)}
    require(parents == {77021: 5032, 77023: 77021}, 'older hierarchy changed')
    return dict(modelDateMa=DATE, polygons=len(valid), features=ids, chains=chains,
                regions=output, identityCollapsed=rigid, assignedParents550Ma=parents,
                rowFields=['CRUST1 zero-based index', 'plate ID', 'support', 'centre feature id'])


if __name__ == '__main__':
    folder = Path(sys.argv[1])
    sources(folder)
    with tempfile.TemporaryDirectory() as tmp:
        with zipfile.ZipFile(folder/'rot.zip') as archive:
            for filename in (STATIC, ROT):
                (Path(tmp)/filename).write_bytes(archive.read(PREFIX+filename))
        print(json.dumps(survey(folder, Path(tmp)), sort_keys=True, indent=1, ensure_ascii=False))
