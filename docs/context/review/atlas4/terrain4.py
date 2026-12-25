"""Spatial record ownership and area-conserving partitions. IDs are local to the physical manifest."""
from collections import Counter
import numpy as np
from scipy.sparse.csgraph import shortest_path
from settings import HERE
from tiles import N,KM,components,arc,LIMIT
from bands4 import classes,profile,summary
from fresh4 import sample
from curved4 import lambert
from seeds import inputs
from pin import digest


def split(p,classes,valid=None):
    if valid is None:
        valid=np.ones(N,bool)
    equal=np.ones(len(p.i),bool)
    for arr in classes:
        assert arr.shape==(N,)
        equal&=arr[p.i]==arr[p.j]
    return components(valid,p.i[equal],p.j[equal])


def partition(cert):
    keys=np.flatnonzero(cert>=0)
    order=keys[np.argsort(cert[keys],kind='stable')]
    unique,start=np.unique(cert[order],return_index=True)
    if not len(keys):
        return {}
    groups=np.split(order,start[1:])
    assert all(c[0]==k for c,k in zip(groups,unique,strict=True))
    return dict(zip(map(int,unique),groups,strict=True))


def refs(kind,ids):
    k,n=np.unique(ids[ids>=0],return_counts=True)
    return [kind+'_'+str(u) for u in k[np.lexsort((k,-n))]]


def linked_sea(p,sea,cells):
    if sea[cells[0]]>=0:
        assert len(np.unique(sea[cells]))==1
        return refs('sea',sea[cells])
    return refs('sea',sea[p.neighbors[cells]].ravel())


def ribbon(p,t,x,obs,w):
    dry=x['z']>0
    code,descriptions,source=classes(w,t.marine)
    # A band may straddle real plate contacts. No inherited flat-map groups.
    climate=split(p,(code,t.sea,w['summer']))
    rock=split(p,(x['owners'],dry))
    assert np.min(rock)>=0 and np.min(climate)>=0
    bands=[]
    measurements=[]
    for k,index in partition(climate).items():
        description=descriptions[code[k]]
        terrain=refs('relief',rock[index])
        seas=linked_sea(p,t.sea,index)
        key='band_'+str(k)
        stats=profile(w,index)
        bands.append(dict(climateBandId=key,bandType=description['types'][0],
                reliefRegionIds=terrain,primaryReliefRegionId=terrain[0],seaRegionIds=seas,**stats))
        # Persist the whole source interval independently of its transformed type.
        annual=w['quarterly'][:,index].mean(1)
        measurements.append(dict(id=key,source=description,areaM2=float(p.area*len(index)),
            samples=len(index),thermalPeak=int(w['summer'][k]),ocean=bool(t.marine[k]),
            firstAddress=k,seasonalKgM2=annual.tolist(),repeat=sample(w['repeat'][1,index]),
            coldDays=float(obs['snowDays'][8:,index].sum(0).mean()),
            warmMeltKgM2=float(obs['melt'][8:,index].sum(0).mean()),
            liquidDeficit=sample(w['deficit'][index]),saturation=float(w['saturation'][index].mean()),
            temperatureK=float(obs['temperature'][8:,index].mean()),
            wind=float(obs['windSpeed'][8:,index].mean()),stormScore=None))
    assert sum(r['samples'] for r in measurements)==N
    summaryData=dict(**summary(w),classification=source,
        alternatives=dict(Counter(str(len(d['source']['types'])) for d in measurements)),
        records=len(bands),sensitive=int(np.sum([len(d['source']['types'])>2 for d in measurements])))
    return rock,climate,bands,measurements,summaryData


def spine(p,cells,peak):
    v=np.asarray(cells,dtype=int)
    assert len(v)>=2
    # Compute the graph diameter in km, not the diameter in display cells.
    idx={k:j for j,k in enumerate(v)}
    g=np.zeros((len(v),len(v)))
    for k in v:
        for i in p.neighbors[k]:
            if i in idx:
                g[idx[k],idx[i]]=arc(p.xyz[k],p.xyz[i])/1000
    assert np.allclose(g,g.T)
    dist=shortest_path(g,directed=False)
    assert np.isfinite(dist).all() and np.max(dist)>0
    a,b=np.unravel_index(dist.argmax(),dist.shape)
    length=float(dist[a,b])
    total=float(g.sum()*.5)
    delta=p.xyz[v[b]]-p.xyz[v[a]]
    axes=delta@np.array([p.east[peak],p.south[peak]]).T
    assert np.linalg.norm(axes)>0 and length<=total*(1+1e-12)
    return dict(distanceKm=length,totalKm=total,direction=axes.tolist(),ends=[int(v[a]),int(v[b])])


def extent(p,cells):
    # Display row spans across a seam are invalid. Unfold the four-neighbour
    # chart along the actual footprint. Flag holonomy for a separate equal-area box.
    ids=set(cells)
    key=cells[0]
    table={key:(0,0,1)}
    todo=[key]
    seam=False
    for u in todo:
        x,y,orient=table[u]
        for j,(dx,dy) in enumerate([(1,0),(-1,0),(0,1),(0,-1)]):
            v=p.neighbors[u,j]
            if v not in ids:
                continue
            turn=j>=2 and v//256==u//256
            seam|=turn or abs(v%256-u%256)>1
            q=(x+dx*orient,y+dy*orient,-orient if turn else orient)
            if v not in table:
                table[v]=q
                todo.append(v)
            elif table[v]!=q:
                return None,'curvature'
    assert len(table)==len(ids)
    xy=np.array(list(table.values()))[:,:2]
    box=int(np.prod(np.ptp(xy,axis=0)+1))
    if len(set(map(tuple,xy)))!=len(ids) or box<len(ids):
        return None,'curvature'
    return float(len(ids)/box),'unfold' if seam else 'native'


def structural(p,x,t,kin,rock,m):
    src=inputs(m['seed'])
    motion=src['motion']
    plates=[d['plateId'] for d in motion]
    index=np.asarray(plates)[x['owners']]
    plateRows=[]
    for k,row in enumerate(motion):
        mask=x['owners']==k
        c=x['q'][mask]
        assert c.size
        plateRows.append(dict(plateId=row['plateId'],seedPoint=row['seedPoint'],
            plateClass='mixed' if (c>.5).any() and (c<=.5).any() else ('continental' if c.mean()>.5 else 'oceanic'),
            upliftBias=None,compressionBias=None,fractureBias=None,arcFormationBias=None,driftBias=row['magnitude']))
    continent=np.where((t.body>=0)&(t.sizes[t.body]>=LIMIT),t.body,-1)
    mountains=[]
    link=np.empty(N,object)
    link[:]=None
    axes={}
    for g in kin['mountains']:
        ids=g['cells']
        rr=refs('relief',rock[ids])
        delta=g['upliftKm']
        total=delta+max(0.,g['peakKm']-delta)
        assert delta>0 and total>=delta and all(link[k] is None for k in ids)
        link[ids]=g['id']
        r=axes[g['id']]=spine(p,ids,g['peak'])
        mountains.append(dict(mountainSystemId=g['id'],systemType='compression_ridge',
                 plateIds=[plates[h] for h in g['plates']],reliefRegionIds=rr,primaryReliefRegionId=rr[0],
                 spineOrientation=None,upliftBias=delta/total,ridgeContinuity=min(1.,r['distanceKm']/r['totalKm'])))
    feeds=[]
    for f in m['centres']:
        ids=np.flatnonzero(x['feedZone']==x['feedZone'][f['peak']])
        assert len(ids)==f['count'] and np.all(x['meltDebit'][ids]>0)
        rr=refs('relief',rock[ids])
        shares=sorted(set(link[ids].tolist())-{None})
        feeds.append(dict(volcanicZoneId=f['id'],sourceType='extensional_melt_supply',
                    plateIds=sorted(set(index[ids].tolist())),reliefRegionIds=rr,mountainSystemIds=shares,
                    primaryReliefRegionId=rr[0],activityBias=None,zoneContinuity=extent(p,ids)[0]))
    assert len(feeds)==len(set(x['feedZone'][x['meltDebit']>0]))
    z=x['z']
    above=z>0
    coastal=(above[:,None]!=above[p.neighbors]).any(1)
    dist=arc(p.xyz[:,None],p.xyz[p.neighbors])/1000
    slope=abs(z[:,None]-z[p.neighbors])*KM/dist
    rough=np.arctan(slope)*2/np.pi
    relief=[]
    for k,ids in partition(rock).items():
        label='emerged' if above[k] else 'submerged'
        relief.append(dict(reliefRegionId=f'relief_{k}',reliefType=label,plateIds=[str(index[k])],
                 continentIds=refs('body',continent[ids]),adjacentSeaRegionIds=linked_sea(p,t.sea,ids),
                 primaryPlateId=str(index[k]),elevationBias=float(np.clip(.5+z[ids],0,1).mean()),
                 ruggednessBias=float(rough[ids].mean()),coastalInfluence=float(coastal[ids].mean())))
    return plateRows,relief,mountains,feeds,link,axes


def make(p,x,t,kin,rock,climate,m):
    # The geological subset has no climate, weather or path dependency.
    plateRows,relief,mountains,feeds,link,axes=structural(p,x,t,kin,rock,m)
    src=inputs(m['seed'])
    index=np.asarray([r['plateId'] for r in plateRows])[x['owners']]
    bodies=partition(t.body)
    continents=[]
    continent=np.where((t.body>=0)&(t.sizes[t.body]>=LIMIT),t.body,-1)
    for g in kin['continents']:
        k=g['anchorCell']
        ids=bodies[k]
        assert len(ids)==g['landCells'] and np.all(continent[ids]==k)
        rr=refs('relief',rock[ids])
        bb=refs('band',climate[ids])
        contours=(t.body[p.i]==k)^(t.body[p.j]==k)
        length=float(p.length[contours].sum())
        shape='connected_coast' if length>0 else None
        continents.append(dict(continentId=f'body_{k}',macroShape=shape,
            nameSeed=f'macro.{src["macroSeed"]}.land.{k}',plateIds=sorted(set(index[ids].tolist())),
            reliefRegionIds=rr,climateBandIds=bb,primaryReliefRegionId=rr[0],primaryClimateBandId=bb[0]))
    assert len(continents)==len(partition(continent))
    seas=[]
    for k,ids in partition(t.sea).items():
        bb=refs('band',climate[ids])
        seas.append(dict(seaRegionId=f'sea_{k}',basinType='open_component' if k==t.ocean else 'inland_component',
                         stormPressure=None,navigability=None,climateBandIds=bb,primaryClimateBandId=bb[0]))
    return dict(plates=plateRows,continents=continents,reliefRegions=relief,seaRegions=seas,
                mountainSystems=mountains,volcanicZones=feeds),link,axes


def water(p,t,x,o,m,rock,climate,mountains,access):
    sink=x['basins']
    above=x['z']>0
    assert np.array_equal(above,sink>=0)
    ids=split(p,(sink,),above)
    rows=[]
    proofs=[]
    terminal=o['terminal'][8:].sum(0)
    runoff=o['runoff'][8:].sum(0)
    assert (runoff>=terminal).all()
    routed=0.
    dry=int(above.sum())
    for k,v in partition(ids).items():
        end=int(sink[k])
        assert np.all(sink[v]==end)
        mouths=np.flatnonzero(x['down'][v]==end)
        seas=[]
        if above[end]:
            assert end in v and x['down'][end]<0
            kind='endorheic'
        else:
            assert len(mouths)>0
            seas=[f'sea_{t.sea[end]}']
            kind='exorheic' if t.marine[end] else 'inland_sea'
        rr=refs('relief',rock[v])
        bb=refs('band',climate[v])
        head=np.setdiff1d(v,x['down'][v])
        assert len(head)>0
        # A peak contacts an actual headwater; not every peak on the same continent.
        linked=sorted(set(mountains[head].tolist())-{None})
        cont,method=extent(p,v)
        geometry=None
        if cont is None:
            geometry=lambert(p,v)
            assert lambert(p,v[::-1])==geometry
            cont=geometry['ratio']
            method='spherical_rim'
        name='drain_'+str(k)
        debit=float(terminal[v].sum()*p.area)
        routed+=debit
        rows.append(dict(riverBasinId=name,basinType=kind,sourceMountainSystemIds=linked,
                  primaryClimateBandId=bb[0],primaryReliefRegionId=rr[0],reliefRegionIds=rr,
                  climateBandIds=bb,terminalSeaRegionIds=seas,catchmentScale=len(v)/dry,basinContinuity=cont))
        proofs.append(dict(id=name,size=len(v),outlet=end,method=method,geometry=geometry,headwaterCount=len(head),
                 channelCells=int((runoff[v]>0).sum()),terminalKg=debit,
                 activeStreams=int(np.isfinite(access['duty'][v]).sum()),
                 allDaysReachable=int(np.isfinite(access['allDays'][v]).sum()),
                 wetCells=int(np.any(o['lake'][8:,v]>0,axis=0).sum()),
                 meltKg=float(o['melt'][8:,v].sum()*p.area),duty=sample(access['duty'][v])))
    assert sum(row['size'] for row in proofs)==dry
    assert abs(routed-terminal.sum()*p.area)<=1.e-10*max(1,routed)
    return ids,rows,proofs
