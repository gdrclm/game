"""Planar, pre-tectonic bodies. No game grid, movement or hydrography here."""
from dataclasses import dataclass
import hashlib
import json
from pathlib import Path

import numpy as np
import shapely as sh

ROOT = Path(__file__).parent
OBS = json.loads((ROOT/'spatial.json').read_text())
EARTH = json.loads((ROOT.parent/'earth/ledger.json').read_text())
STATES = EARTH['states']
T = np.array([s['T'] for s in STATES])
M = T*np.array([s['rho'] for s in STATES])
CODES = np.array([s['type'] for s in STATES])
FRAME = sh.box(-32,-24,32,24)
VERSION = OBS['version']


def digest(value):
    return hashlib.sha256(json.dumps(value,sort_keys=True,allow_nan=False).encode()).hexdigest()


def random_stream(seed, tag):
    return np.random.Generator(np.random.PCG64(int(digest([VERSION,seed,tag]),16)))


@dataclass(frozen=True)
class Piece:
    source: str
    polygon: object
    profiles: tuple


@dataclass(frozen=True)
class Body:
    key: str
    priority: int
    sample: int
    geometry: object
    pieces: tuple


def cross_sections(sample):
    """Output strips as pairs of endpoints. Each station owns its measured area."""
    bands = sample['stations']
    widths = np.array([b['area'] for b in bands])
    y = np.array([b['offset'] for b in bands])
    x = np.arange(len(y))-(len(y)-1)/2
    low = np.column_stack((x,y-widths/2))
    high = np.column_stack((x,y+widths/2))
    # Integral of the linearly varying width from station i to the
    # ownership cut must equal w_i/2. Rationalized positive root.
    a,b = widths[:-1],widths[1:]
    u = (np.sqrt(a)/(np.sqrt(a)+np.sqrt(b)))[:,None]
    def cuts(line):
        mid = line[:-1]+u*(line[1:]-line[:-1])
        return np.vstack([line[0]-[.5,0],mid,line[-1]+[.5,0]])
    bottom,top = cuts(low),cuts(high)
    return np.stack((bottom[:-1],low,bottom[1:],top[1:],high,top[:-1]),axis=1)


def marked_body(key, priority, sample, xy, theta):
    cos,sin = np.cos(theta),np.sin(theta)
    vertices = cross_sections(sample)@np.array([[cos,sin],[-sin,cos]])+xy
    polygons = sh.polygons(vertices)
    shell = sh.coverage_union_all(polygons)
    assert shell.geom_type=='Polygon' and shell.is_valid and not shell.interiors
    assert abs(shell.area-sample['area']) < 1e-10
    parts=[]
    for poly,band in zip(polygons,sample['stations']):
        assert abs(band['area']-poly.area)<1e-11
        marks=tuple((idx,w) for idx,w in band['profiles'])
        assert all(w>0 and CODES[idx]==sample['code'] for idx,w in marks)
        assert abs(sum(w for _,w in marks)-1)<1e-12
        parts.append(Piece(key,poly,marks))
    return Body(key,priority,sample['id'],shell,tuple(parts))


def make_sources(seed):
    if type(seed) is not int or not 0<=seed<2**32:
        raise ValueError('Expected uint32 body sub-seed')
    prefix = f'body-v1/{seed:08x}/'
    pool=OBS['donors']
    halo=max(float(np.linalg.norm(cross_sections(s),axis=-1).max()) for s in pool)
    span=np.array([32,24])+halo
    centers=random_stream(seed,'centers')
    count=centers.poisson(OBS['rate']*4*np.prod(span))
    bodies=[]
    for k,xy in enumerate(centers.uniform(-span,span,(count,2))):
        rng=random_stream(seed,['mark',k])
        sample=pool[rng.integers(len(pool))]
        if not sh.intersects(FRAME,sh.Point(*xy)) and sh.distance(FRAME,sh.Point(*xy))>halo:
            continue
        body=marked_body(prefix+str(k),int(rng.bit_generator.random_raw()),sample,xy,rng.uniform(0,2*np.pi))
        if body.geometry.intersects(FRAME):
            bodies.append(body)
    # A finite set of substrate sites is sufficient if every point within
    # the frame has a closer site than any omitted exterior one.
    margin=12.
    span=np.array([32,24])+margin
    rng=random_stream(seed,'substrate')
    count=rng.poisson(OBS['a1']['siteRate']*4*np.prod(span))
    sites=rng.uniform(-span,span,(count,2))
    tiles=sh.get_parts(sh.voronoi_polygons(sh.multipoints(sites),extend_to=FRAME,ordered=True))
    assert len(tiles)==count
    marks=np.flatnonzero(CODES=='A1')
    weights=np.array([STATES[k]['area'] for k in marks])
    selected=random_stream(seed,'substrateProfiles').choice(marks,count,p=weights/weights.sum())
    base=[]
    for i,poly in enumerate(sh.intersection(tiles,FRAME)):
        if poly.area>0:
            assert np.linalg.norm(sh.get_coordinates(poly)-sites[i],axis=1).max()<margin
            base.append(Piece(prefix+'A1',poly,((int(selected[i]),1.),)))
    return bodies,base


def owned(bodies,base):
    if len({s.key for s in bodies})!=len(bodies):
        raise ValueError('Duplicate source')
    out=[]
    taken=sh.Polygon()
    for b in sorted(bodies,key=lambda x:(x.priority,x.key),reverse=True):
        for piece in b.pieces:
            polygon=piece.polygon.intersection(FRAME).difference(taken)
            if polygon.area>0:
                out.append(Piece(piece.source,polygon,piece.profiles))
        taken=taken.union(b.geometry.intersection(FRAME))
    for piece in sorted(base,key=lambda p:p.polygon.wkb):
        polygon=piece.polygon.difference(taken)
        if polygon.area>0:
            out.append(Piece(piece.source,polygon,piece.profiles))
    validate(out,FRAME)
    return out


def validate(pieces,frame):
    polys=[p.polygon for p in pieces]
    if not polys or not sh.is_valid(polys).all():
        raise ValueError('Empty or invalid geometry')
    union=sh.union_all(polys)
    if union.symmetric_difference(frame).area>1e-9 or abs(sum(sh.area(polys))-union.area)>1e-9:
        raise ValueError('Gap, overlap or spill')
    for piece in pieces:
        if not piece.source or not piece.polygon.area>0 or not all(
                type(k) is int and 0<=k<len(T) and 0<w<=1 for k,w in piece.profiles):
            raise ValueError('Invalid ownership')
        if not abs(sum(w for k,w in piece.profiles)-1)<1e-12:
            raise ValueError('Invalid material mix')


def fingerprint(pieces):
    return digest([(p.source,p.polygon.wkb_hex,p.profiles) for p in pieces])


def project(pieces,width,height,step):
    if not all(type(v) is int and v>0 for v in [width,height]) or not np.isfinite(step) or step<=0:
        raise ValueError('Bad resolution')
    x0,y0=width*step/2,height*step/2
    frame=sh.box(-x0,-y0,x0,y0)
    if not FRAME.covers(frame):
        raise ValueError('Outside source domain')
    y,x=np.indices((height,width))
    x,y=x.ravel()*step-x0,y0-y.ravel()*step
    cells=sh.box(x,y-step,x+step,y)
    polys=np.array([p.polygon for p in pieces])
    keys=sorted({p.source for p in pieces})
    index={key:i for i,key in enumerate(keys)}
    labels=np.array([index[p.source] for p in pieces])
    marks=np.zeros((len(pieces),len(STATES)))
    for i,p in enumerate(pieces):
        for k,w in p.profiles:
            marks[i,k]+=w
    cell,piece=sh.STRtree(polys).query(cells)
    frac=sh.area(sh.intersection(cells[cell],polys[piece]))/step**2
    cover=np.zeros((len(cells),len(keys)))
    fractions=np.zeros((len(cells),len(STATES)))
    # Sparse witnesses retain the joint distribution of origin and profile.
    witnesses=[]
    for c,i,a in zip(cell,piece,frac):
        if a>0:
            cover[c,labels[i]]+=a
            fractions[c]+=a*marks[i]
            witnesses.append((int(c),int(i),float(a)))
    for f in [cover,fractions]:
        if not (np.all(f>=0) and np.max(abs(f.sum(1)-1))<1e-10):
            raise ValueError('Invalid area weights')
    thick,mass=fractions@T,fractions@M
    density=mass/thick
    assert np.isfinite(density).all() and (thick>0).all() and (density>EARTH['water']).all()
    assert (density<EARTH['mantle'][1]).all()
    # Independent integral over clipped source polygons.
    area=sh.area(sh.intersection(polys,frame))
    ref=area@marks
    direct=np.bincount(labels,area,minlength=len(keys))
    residuals=dict(area=float(np.max(abs(cover.sum(0)*step**2-direct))),
                   profiles=float(np.max(abs(fractions.sum(0)*step**2-ref))),
                   thickness=float(abs(thick.sum()*step**2/(ref@T)-1)),
                   mass=float(abs(mass.sum()*step**2/(ref@M)-1)))
    assert max(residuals.values())<1e-8
    types=fractions.reshape(len(cells),-1,4).sum(2)
    return dict(width=width,height=height,step=step,keys=keys,origin=cover.argmax(1),
                profile=fractions.argmax(1),kind=types.argmax(1),T=thick,rho=density,mass=mass,
                cover=cover,fractions=fractions,witnesses=sorted(witnesses),errors=residuals)
