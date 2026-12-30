"""Measurements for continental cores, island approaches and all possible transfers."""
from pathlib import Path
import json
import numpy as np
import sys
from scipy.sparse import csr_matrix
from scipy.sparse.csgraph import connected_components
from route_state import E,read,content,unpack,fingerprint,Planet,load,PRIMARY,N,require
from sphere import arc,R
from pin import KM
from environment_join import put

VERSION='lab-transport-support-1'


def reach(s):
    row=next(v for v in read(E/'axis-reach.json') if v['i']==s.meta['i'])
    v=unpack(s.base/f'{s.s}-reach.npz')
    require(all(row[k]==x for k,x in s.meta.items()) and row['proof']==content(v),'incompatible reach')
    require(np.array_equal(v['order'],s.hubs) and np.array_equal(v['rootTokens'],s.t.tokens[s.deep]) and
            np.array_equal(v['body'],s.bodies),'different cores')
    return v


def dry_components(s):
    # A core amount is measured over the original land body and the entire year.
    p,t=s.p,s.t
    wet=t.liquid
    active=s.calendar&~wet
    masks,ticks=np.unique(np.packbits(active,axis=1),return_counts=True,axis=0)
    core=s.ids
    cellTime=np.zeros(len(core),np.int64)
    neighbours=[set() for x in core]
    for bits,count in zip(masks,ticks,strict=True):
        a=np.unpackbits(bits,count=N).astype(bool)
        choose=a[p.i]&a[p.j]
        g=csr_matrix((np.ones(choose.sum(),bool),(p.i[choose],p.j[choose])),shape=(N,N))
        _,parts=connected_components(g,directed=False)
        area=np.bincount(parts[a],minlength=N)
        cellTime+=area[parts[core]]*count
        together=(parts[core,None]==parts[None,core])&a[core,None]&a[None,core]
        assert not np.any(together&(s.bodies[:,None]!=s.bodies[None,:]))
        for j,row in enumerate(together):
            neighbours[j].update(k for k in np.nonzero(row)[0] if j!=k)
    require(np.all((cellTime>0)&(cellTime<=len(active)*t.sizes[s.bodies])),'cohesion')
    return cellTime,neighbours


def drainage(s):
    p,t=s.p,s.t
    cells=np.flatnonzero(~t.liquid)
    down=s.down
    ids=s.coord['drainage']
    count=np.ones(N,int)
    real=np.zeros((4,N),int)
    above=cells[down[cells]>=0]
    src=above[~t.liquid[down[above]]]
    dst=down[src]
    require(np.all(s.z[src]>s.z[dst]) and np.all(ids[src]==ids[dst]),'ruptured basin')
    sizes=np.bincount(ids[cells],minlength=N)
    for k in src[np.argsort(-s.z[src],kind='stable')]:
        d=down[k]
        count[d]+=count[k]
        real[:,d]+=s.runoff[:,k]>0
    require(np.all(count[cells]<=sizes[ids[cells]]),'drainage area')
    # Upstream area, actual persistent merger of tributaries, and lake contact are distinct.
    through=(real>=2).all(0)&(s.runoff>0).all(0)
    flood=(~t.liquid)&(~s.calendar.all(0))
    fringe=flood[p.neighbors].any(1)
    fraction=(count[cells]-1)/np.maximum(1,sizes[ids[cells]]-1)
    info=np.column_stack((cells,ids[cells],through[cells].astype(int),fringe[cells].astype(int))).tolist()
    return dict(geometry=info,upstream=fraction.tolist(),riverCells=int(through[cells].sum()),
                fringeCells=int(fringe[cells].sum()))


def surface_metrics(s):
    p,t=s.p,s.t
    adjacent=p.neighbors
    # Horizontal projection of a unit step along the observed slope. The same
    # elevation support is used on both sides, independently of subcell refinement.
    length=arc(p.xyz[:,None],p.xyz[adjacent])/1000.
    projection=length/np.hypot(length,(s.z[adjacent]-s.z[:,None])*KM)
    valid=~t.liquid[adjacent]
    size=valid.sum(1)
    scores=np.divide((projection*valid).sum(1),size,where=size>0,out=np.ones(N))
    # A one-cell island has no dry macro edge. Its internal grade comes from the measured refinement.
    void=~t.liquid&(size==0)
    same=(t.parent[t.i]==t.parent[t.j])&void[t.parent[t.i]]
    u,v=t.i[same],t.j[same]
    km=t.km[same]
    lengths=np.bincount(t.parent[u],weights=km,minlength=N)
    projected=np.bincount(t.parent[u],weights=np.hypot(km,(t.z[u]-t.z[v])*KM),minlength=N)
    require((lengths[void]>0).all(),'no dry internal support')
    scores[void]=lengths[void]/projected[void]
    coast=(t.liquid[adjacent]).any(1)
    barrier=((t.body[adjacent]==t.body[:,None])&~t.clear[adjacent]).any(1)
    ext=(t.access[adjacent]!=t.access[:,None])
    return scores,coast,barrier,ext


def interiors(s):
    p,t=s.p,s.t
    count,near=dry_components(s)
    scores,coast,barrier,ext=surface_metrics(s)
    main=set(v['anchorCell'] for v in s.kin['continents'])
    rows=[]
    bodies={}
    for j,h in enumerate(s.hubs):
        u=int(s.bodies[j])
        idx=np.flatnonzero(t.access==h)
        assert len(idx) and np.all(t.body[idx]==u)
        if str(u) not in bodies:
            m=t.body==u
            observed=t.access[m]
            bodies[str(u)]=dict(area=int(m.sum()),sectors=int(np.unique(observed[observed>=0]).size),
                coast=float(coast[m].mean()),isMain=u in main,temperature=float(s.temperature[m].mean()),
                humidity=float(s.humidity[m].mean()),season=float(s.seasonality[m].mean()),
                decay=float(s.decay[m].mean()),storm=float(s.storm[m].mean()),stress=float(s.stress[m].mean()))
        cell=int(s.ids[j])
        rows.append(dict(access=int(h),body=u,cell=cell,token=int(t.tokens[s.deep[j]]),rock=int(s.coord['rock'][cell]),
                    index=j,cells=idx.tolist(),cellTime=int(count[j]),adjacent=sorted(int(s.hubs[q]) for q in near[j]),
                    outside=int(ext[idx].sum()),coast=float(coast[idx].mean()),
                    passability=float(scores[idx].mean()),stress=float(s.stress[idx].mean()),
                    barriers=int(barrier[idx].sum())))
    return bodies,rows


def openings(s):
    t=s.t
    a=s.coast
    groups=a['contacts']
    first=np.unique(a['link'],return_index=True)[1]
    order=s.slots[first]
    require(np.array_equal(order[a['link']],s.slots),'contact shared by different approaches')
    signal=a['signals']
    lengths=np.bincount(a['link'],weights=s.bearing['km'])
    columns=np.stack([(signal&v>0).sum(1) for v in (1,2,32,64)],axis=1)
    cells=groups[:,:2]
    require(np.array_equal(cells,t.portToken[first]//64),'unmapped approach')
    grade=s.bearing['parentSlope']
    require(np.array_equal(grade[first][a['link']],grade),'slope at shared contact')
    # Use the shortest actual edge only as a reference. Keep all edges in search.
    best=np.lexsort((t.portToken[:,1],t.portToken[:,0],t.coastDistance,a['link']))
    choice=best[np.unique(a['link'][best],return_index=True)[1]]
    require(np.array_equal(a['link'][choice],np.arange(len(groups))),'missing cell portal')
    links=[dict(profile=int(order[j]),land=int(u),water=int(v),bank=int(t.portToken[choice[j],0]),
                sea=int(t.portToken[choice[j],1]),km=float(t.coastDistance[choice[j]]),width=float(lengths[j]),
                slope=float(grade[choice[j]]),ticks=columns[j].tolist())
           for j,(u,v) in enumerate(cells)]
    return links


def describe(s):
    v=reach(s)
    b,core=interiors(s)
    input=drainage(s)
    contacts=openings(s)
    tag=dict(**s.meta,version=VERSION,reach=content(v),steps=len(s.calendar),referenceKm=np.pi*R/1000.,
             anchors=len(core),landfalls=len(s.slots),transfers=len(contacts),profiles=len(s.profiles))
    packet=dict(**tag,bodies=b,cores=core,drainage=input,contacts=contacts)
    sig=put(s.base/f'{s.s}-origins.json',packet)
    print(s.s,len(core),len(b),len(contacts),input['riverCells'],input['fringeCells'],file=sys.stderr,flush=True)
    return dict(**tag,sha=sig,core=fingerprint(core),contact=fingerprint(contacts),drain=fingerprint(input),
         shared=len(b),river=input['riverCells'],fringe=input['fringeCells'])


if __name__=='__main__':
    out=Path(sys.argv[1])
    p=Planet()
    ids=list(map(int,sys.argv[2:])) or PRIMARY
    print(json.dumps([describe(load(out,p,i)) for i in ids],indent=1,allow_nan=False))
