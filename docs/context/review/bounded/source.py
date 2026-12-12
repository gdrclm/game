"""Static inherited materials. Never consumes water, present velocities, or a land mask."""
import json
from pathlib import Path
import sys
from collections import defaultdict, Counter
import numpy as np
import shapely as sh
from shapely.affinity import affine_transform

ROOT=Path(__file__).resolve().parent
F=ROOT.parent/'composite'
sys.path.insert(0,str(F))
from survey import b,s,S,load
VERSION='bounded-inheritance-lab-v1'
DIR=[(-1,0),(1,0),(0,1),(0,-1)]


def rng(key,tag):
    return b.random_stream(key,[VERSION,tag])


def catalog(folder):
    typ,data,ids,lat,group,_=load(folder)
    layers=-np.diff(s.read(folder,'crust1.0.tar.gz','crust1.bnds')[:,2:],axis=1)
    masses=layers*s.read(folder,'crust1.0.tar.gz','crust1.rho')[:,2:8]
    pair=np.stack((layers,masses),axis=-1)
    assert (pair>=0).all() and np.array_equal(layers==0,masses==0)
    assert np.max(abs(pair.sum(1)-data[:,[0,2]]))<1e-10
    table=json.loads((F/'templates.json').read_text())
    bodies={}
    for key,v in table.items():
        # Only aggregate moments and the unordered inventory survive extraction.
        p=np.array(v['boxes'])
        size=p[:,2:]-p[:,:2]
        x=(p[:,2:]+p[:,:2])/2
        w=size.prod(1)
        inertia=(x.T*w)@x+np.diag(w@(size**2)/12)
        a,c=np.linalg.eigvalsh(inertia)
        body=int(key)
        profiles=np.flatnonzero(ids==body)
        assert sorted(v['source'])==profiles.tolist()
        bodies[body]=dict(ids=profiles,area=w.sum(),aspect=np.sqrt(c/a),holes=v['shape']['holes'],
                          multi=v['shape']['multi'],routes=[])
    paths=json.loads((F/'transects.json').read_text())['paths']
    assert len(paths)==639 and sum(bool(p['zone']) for p in paths)==573
    for p in paths:
        t=[p['start'],*p['zone'],p['end']]
        assert ids[t[0]]==p['body'] and typ[t[-1]]=='A1'
        assert set(typ[p['zone']])<={'S-','C-','T-','U-'}
        bodies[p['body']]['routes'].append(t)
    bg={}
    area=np.cos(lat)*2*np.sin(np.pi/360)*s.R/s.STEP
    for k in np.unique(group[typ=='A1']):
        select=np.flatnonzero(group==k)
        bg[k]=(select,area[select]/area[select].sum())
    return dict(bodies=bodies,group=group,pair=pair,area=area,bg=bg,typ=typ)


def grow(n,holes,gen):
    # Edges are sampled uniformly. An exposed edge gives one opportunity to join.
    cells={(0,0)}
    front=DIR.copy()
    while len(cells)<n+holes:
        pick=int(gen.integers(len(front)))
        pt=front[pick]
        front[pick]=front[-1]
        front.pop()
        if pt in cells:
            continue
        x,y=pt
        # A new tile must meet the existing complex in one connected arc.
        # Do not enclose an unmeasured lacuna by joining two separated arcs.
        ring=[(x+i,y+j) in cells for i,j in
              [(-1,-1),(0,-1),(1,-1),(1,0),(1,1),(0,1),(-1,1),(-1,0)]]
        if sum(v and not ring[k-1] for k,v in enumerate(ring))!=1:
            continue
        cells.add(pt)
        front.extend((x+a,y+c) for a,c in DIR if (x+a,y+c) not in cells)
    # Interior elements with all eight neighbours can be left to the substrate
    # without breaking the four-connected component.
    inside=[(x,y) for x,y in sorted(cells) if all((x+i,y+j) in cells for i in (-1,0,1) for j in (-1,0,1))]
    gen.shuffle(inside)
    for _ in range(holes):
        if not inside:
            raise ValueError('Unresolved topology')
        x,y=inside.pop()
        cells.remove((x,y))
        inside=[(i,j) for i,j in inside if max(abs(x-i),abs(y-j))>1]
    return sorted(cells)


def draw(o,db):
    spec=db['bodies'][o.sample]
    ids=spec['ids'].copy()
    pts=grow(len(ids),spec['holes'],rng(o.key,'growth'))
    step=np.sqrt(spec['area']/len(ids))*np.array([np.sqrt(spec['aspect']),1/np.sqrt(spec['aspect'])])
    origin=(np.mean(pts,axis=0)+.5)*step
    seed=int(o.key.split('/')[1],16)
    mark=b.random_stream(seed,['mark',int(o.key.split('/')[-1])])
    assert b.OBS['donors'][mark.integers(len(b.OBS['donors']))]['id']==o.sample
    assert int(mark.bit_generator.random_raw())==o.priority
    theta=mark.uniform(0,2*np.pi)
    c,z=np.cos(theta),np.sin(theta)
    center=o.geometry.centroid
    def box(lo,hi):
        p=sh.box(*(lo-origin),*(hi-origin))
        return affine_transform(p,[c,-z,z,c,center.x,center.y])
    sites=set(pts)
    edges=[(p,i) for p in pts for i,(dx,dy) in enumerate(DIR) if (p[0]+dx,p[1]+dy) not in sites]
    gen=rng(o.key,'profiles')
    gen.shuffle(edges)
    routes=spec['routes'].copy()
    gen.shuffle(routes)
    assigned={}
    proposals=[]
    used=set()
    rejected=Counter()
    for path in routes:
        if used.intersection(path):
            rejected['sharedRecord']+=1
            continue
        while edges and edges[-1][0] in assigned:
            edges.pop()
        if not edges:
            rejected['noFace']+=1
            continue
        site,face=edges.pop()
        assigned[site]=path[0]
        used.update(path)
        # Match the area of each measured material parcel, in original order.
        axis=face//2
        sense=1 if DIR[face][axis]>0 else -1
        lo=np.array(site)*step
        hi=(np.array(site)+1)*step
        cursor=(hi if sense>0 else lo)[axis]
        strip=[]
        for idx in path[1:]:
            next_edge=cursor+sense*db['area'][idx]/step[1-axis]
            lo[axis],hi[axis]=sorted([cursor,next_edge])
            poly=box(lo,hi)
            assert abs(poly.area-db['area'][idx])<1e-10
            strip.append((poly,idx))
            cursor=next_edge
        proposals.append((o.key,path[0],strip))
    rest=[int(i) for i in ids if i not in used]
    gen.shuffle(rest)
    cells=[]
    for p in pts:
        idx=assigned[p] if p in assigned else rest.pop()
        cells.append((box(np.array(p)*step,(np.array(p)+1)*step),idx))
    shell=sh.union_all([p for p,_ in cells])
    assert shell.is_valid and shell.geom_type=='Polygon' and abs(shell.area-spec['area'])<1e-8
    assert len(shell.interiors)>=spec['holes'] and sorted(i for _,i in cells)==ids.tolist()
    def gaps(lines):
        groups=defaultdict(list)
        for i,j in lines:
            groups[i].append(j)
        return sum(max(q)-min(q)+1!=len(q) for q in groups.values())
    diagnostics=dict(key=o.key,sample=o.sample,priority=str(o.priority),cells=len(pts),
                     holes=len(shell.interiors),observedHoles=spec['holes'],
                     multi=gaps(pts)+gaps((y,x) for x,y in pts),observedMulti=spec['multi'],
                     area=shell.area,crop=shell.intersection(b.FRAME).area,
                     shape=b.digest(pts),perimeter=shell.length)
    return shell,cells,proposals,rejected,diagnostics


def initial(key,db,*,transitions=True,drop=None,reverse=False):
    src,base=b.make_sources(key)
    if drop is not None and drop not in {o.key for o in src}:
        raise ValueError('Missing source')
    if reverse:
        src.reverse()
        base.reverse()
    pieces=[]
    records=[]
    def emit(source,poly,idx,role,trace):
        if poly.area>0:
            pieces.append(b.Piece(source,poly,((int(db['group'][idx]),1.),)))
            records.append((int(idx),role,trace))
    proposals=[]
    excluded=Counter()
    taken=sh.Polygon()
    origins=[]
    for o in sorted(src,key=lambda x:(x.priority,x.key),reverse=True):
        if o.key==drop:
            continue
        shell,cells,claims,rejected,stats=draw(o,db)
        proposals.extend(claims)
        excluded.update(rejected)
        stats['visible']=shell.intersection(b.FRAME).difference(taken).area
        origins.append(stats)
        for poly,i in cells:
            emit(o.key,poly.intersection(b.FRAME).difference(taken),i,'core',None)
        taken=taken.union(shell.intersection(b.FRAME))
    substrate=f'body-v1/{key:08x}/A1'
    paths=[]
    reserved=[]
    if transitions:
        for owner,start,strip in proposals:
            trace=owner+'/'+str(start)
            whole=sh.union_all([p for p,_ in strip])
            if not b.FRAME.covers(whole):
                excluded['clip']+=1
                continue
            if whole.intersection(taken).area>1e-10 or any(
                    sh.intersection(p,q).area>1e-10 for p,_ in strip for q in reserved):
                excluded['occupied']+=1
                continue
            donor=next((p.polygon for p,(i,_,_) in zip(pieces,records)
                        if p.source==owner and i==start),None)
            if donor is None or donor.distance(whole)>1e-10:
                excluded['noContact']+=1
                continue
            for poly,i in strip[:-1]:
                emit(owner,poly,i,'margin',trace)
            emit(substrate,*strip[-1],'end',trace)
            paths.append(dict(key=trace,profiles=[start,*[i for _,i in strip]]))
            taken=taken.union(whole)
            reserved.extend(p for p,_ in strip)
    for tile in sorted(base,key=lambda p:p.polygon.wkb):
        choices,w=db['bg'][tile.profiles[0][0]]
        idx=int(rng(key,tile.polygon.wkb_hex).choice(choices,p=w))
        for poly in sh.get_parts(tile.polygon.difference(taken)):
            emit(substrate,poly,idx,'background',None)
    b.validate(pieces,b.FRAME)
    return pieces,records,dict(hash=b.digest([b.fingerprint(pieces),records]),origins=origins,
                                 paths=paths,excluded=dict(excluded))


def reservoir(db,records):
    stock=db['pair'][[i for i,_,_ in records]]
    if not (np.isfinite(stock).all() and (stock>=0).all() and
            np.array_equal(stock[:,:,0]==0,stock[:,:,1]==0)):
        raise ValueError('Invalid layer stock')
    return stock.reshape(len(records),12)


def project(parts,records,db,shape):
    from model import projection
    g,weights,areas=projection(parts,shape)
    layers=reservoir(db,records)
    mapped=weights@layers
    sums=mapped.reshape(-1,6,2).sum(1)
    err=np.max(abs(mapped.sum(0)*shape[2]**2-areas@layers)/np.maximum(1,areas@layers))
    assert err<1e-10
    roles=np.array([r[1] for r in records])
    fractions=weights@np.column_stack([roles=='core',roles=='margin',np.isin(roles,['background','end'])]).astype(float)
    assert np.max(abs(fractions.sum(1)-1))<1e-10
    assert np.all(sums[:,0]>0) and np.all(sums[:,1]/sums[:,0]<3.34)
    return g,mapped,sums,fractions,float(err)
