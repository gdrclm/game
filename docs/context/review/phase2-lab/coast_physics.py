"""Measured profile support on actual wet/dry interfaces. No route or pressure labels upstream."""
import json
import sys
from pathlib import Path
from types import SimpleNamespace
import numpy as np
from coast_outlets import E,read,sha256,content,states,Planet,load,require,put,KM,NAMES
from coast_metric import geometry,measure,coordinates,SLOTS
from proof4 import unpack
from bands4 import inputs
from simulation import save
from sphere import xyz

VERSION='lab-spherical-approach-1'
# Vary the optical depth convention independently of climate and of the shape of the worlds.
INTERVALS=(.1,.2,.3)


def received(base,s,key,seal):
    data=(base/f'{s}-{key}.json').read_bytes()
    require(sha256(data).hexdigest()==seal,'unbound '+key)
    return json.loads(data)


def shape(p,sea,bank,water):
    """Openness across the seaward faces, enclosure and turning at one common scale."""
    cells=np.arange(len(sea))[:,None]
    direction=np.arange(4)[None,:]
    sides=measure(cells%256,cells//256,direction,1.,32)
    dry=sea<0
    facing=dry[p.neighbors]
    inner=~facing
    coast=facing.any(1)&~dry
    shore=(sides*facing).sum(1)
    rim=sides.sum(1)
    onward=inner&~coast[p.neighbors]
    outer=(sides*onward).sum(1)
    hull=shore/rim
    reach=np.divide(outer,rim-shore,out=np.zeros_like(outer),where=inner.any(1))
    # A fully landlocked cell has no cross-cell edge. It can still contain wet subcells.
    require((coast[water]).all() and (dry[bank]).all(),'wrong shoreline side')
    # Circular variance of the *contact directions at a common water centre*.
    # This explicitly includes opposing shores of a narrow channel.
    i,j=np.where(coast[:,None]&facing)
    x,y=p.xyz[i],p.xyz[p.neighbors[i,j]]
    tang=y-x*np.einsum('ij,ij->i',x,y)[:,None]
    tang/=np.linalg.norm(tang,axis=1)[:,None]
    total=np.zeros_like(p.xyz)
    np.add.at(total,i,tang*sides[i,j,None])
    ratio=np.linalg.norm(total[coast],axis=1)/shore[coast]
    require(np.max(ratio)<=1+1.e-12,'directional concentration')
    dispersion=np.zeros(len(dry))
    dispersion[coast]=1.-np.minimum(1.,ratio)
    require(np.all((reach>=0)&(reach<=1.+1.e-12)),'exposure')
    return dict(enclosureScore=hull[water],edgeExposure=np.minimum(1.,reach[water]),
                shorelineComplexity=dispersion[water],adjacentLandEdgeRatio=facing[water].mean(1),
                shorelineAdjacency=inner[bank].mean(1))


def profile(x,table,km):
    a,b=table['pairs'].T
    values=x['fineZ'].reshape(-1,SLOTS)
    indices=x['fineIds']
    rank=np.full(len(x['z']),-1)
    rank[indices]=np.arange(len(indices))
    def elevation(c):
        i=rank[c//SLOTS]
        require((i>=0).all(),'missing refined cell')
        return values[i,c%SLOTS]*KM
    ground,depth=elevation(a),-elevation(b)
    require(np.all((depth>=0)&(ground>0)) and np.all(table['km']>0),'wrong bathymetric pair')
    slope=(ground+depth)/table['km']
    require(np.allclose(slope,table['slope'],rtol=1.e-13,atol=0.),'different local rise')
    xx,yy=coordinates(a)
    A=xyz(xx,yy)
    xx,yy=coordinates(b)
    B=xyz(xx,yy)
    require(np.isfinite(A+B).all() and np.all(km>0),'invalid spherical position')
    return dict(km=km,depthKm=depth,groundKm=ground,slope=slope,hazardRoughness=slope/np.hypot(slope,1.))


def partition(depth,limit):
    if not (np.isfinite(limit) and limit>0 and np.isfinite(depth).all() and np.all(depth>=0)):
        raise ValueError('unsupported depth')
    return limit/np.maximum(limit,depth)


def circulation(m,ledger,g,coast,water,dry):
    """Per-pair timing. The core is a physical interior point, not a town."""
    signals=g['signals']
    n=m['steps']
    opened=(signals&1)>0
    core=(signals&32)>0
    to=(signals&2)>0
    require(not ((to|core)&~opened).any(),'unavailable land or sea')
    idx=g['link']
    steps=opened.sum(1)
    ids=np.unique(idx)
    require(len(ids)==len(signals),'unrepresented contact')
    require(np.array_equal(water,g['contacts'][idx,1]) and np.array_equal(dry,g['contacts'][idx,0]),'opposite sides')
    require(np.array_equal(coast['window'],ledger['tick'][:,NAMES.index('ocean')]),'foreign sea')
    nav=coast['neighbor'].sum(0)[water]
    require(np.all(steps[idx]<=nav),'open without water access')
    return dict(navigabilitySupport=nav/(4*n),open=steps[idx]/(4*n),otherBody=to.mean(1)[idx],
                toCore=core.mean(1)[idx],coreTransfer=((signals&64)>0).mean(1)[idx])


def summarize(packet,coord,raw,bank,sea,sections,sources,main):
    result=[]
    coast=packet['coastContacts']
    access=np.bincount(bank['access'])
    size=np.bincount(coord['body'][coord['body']>=0])
    # The body and end-of-observation access IDs are different physical partitions.
    dryCell=bank['pairs'][:,0]//SLOTS
    group=np.full(len(coord['body']),-1)
    group[dryCell]=bank['access']
    require(np.array_equal(group[dryCell],bank['access']),'two access IDs at the same bank')
    for item,q in zip(coast,sections['entries'],strict=True):
        j=np.asarray(item['rows'])
        length=raw['km'][j]
        node=item['coastalNodeId']
        require(np.isclose(length.sum(),q['km']) and q['coastalNodeId']==node,'length')
        require(np.all(bank['access'][j]==item['sourceAccess']) and access[item['sourceAccess']]>=len(j),'wrong dry incidence')
        values={k:float(np.average(v[j],weights=length)) for k,v in raw.items() if k!='km'}
        for key,label in (('open','open'),('otherBody','otherBody'),('toCore','dryCore'),('coreTransfer','coreToCore')):
            require(np.isclose(values[key],sum(q[label]['accessibleKmDays'])/(360*q['km']),atol=1.e-12),'lost intervals')
        member=item['area']
        a=item['sourceAccess']
        require(member>=0 and size[member]>=sources[a]>0,'invalid attached body')
        ocean=sea[item['seaRegionId']]
        best=item['leastSlope']
        b=best['index']
        require(b in j and bank['pairs'][b].tolist()==best['tokens'] and
                np.isclose(raw['slope'][b],raw['slope'][j].min(),rtol=1.e-11,atol=1.e-11),'anchor')
        domains={}
        for d in INTERVALS:
            h=partition(raw['depthKm'][j],d)
            zones=np.column_stack([h>=.66,(h>=.33)&(h<.66),h<.33])
            means=length@zones/length.sum()
            assert np.isclose(means.sum(),1.)
            domains[str(d)]=dict(mean=float(np.average(h,weights=length)),ratios=means.tolist(),
                           edge=int(np.count_nonzero(h<=.02)))
        result.append(dict(coastalNodeId=node,continentId=item['continentId'],islandId=item['islandId'],
            islandGroupId=item['islandGroupId'],local=packet['entries'][len(result)]['local'],area=member,
            isMain=member in main,access=a,seaRegionId=item['seaRegionId'],waterType=ocean['basinType'],
            bank=best,reliefRegionId='relief_'+str(coord['rock'][best['land']]),landCount=int(size[member]),
            accessibleCount=int(sources[a]),km=q['km'],ports=len(j),shelf=domains,values=values))
    return result
def read_surface(out,p,row,source,record,front,mouth):
    base,(m,x,o,f,g,packet,coord,env)=load(out,p,row,source,record)
    s=m['seed']
    w=unpack(base/f'{s}-berths.npz')
    streams=received(base,s,'mouth',mouth['sha'])
    sections=received(base,s,'front',front['sha'])
    for item in (sections,streams):
        require(item['origin']==row['origin'] and item['seed']==s,'physical source')
    require(sections['parent']==record['sha']==streams['coast'] and streams['clock']==row['clock'],'time source')
    coast=unpack(base/f'{s}-seas.npz')
    require(content(coast)==source['certificate']['seas'] and content(w)==record['source'],'wrong sea')
    return base,m,x,o,f,g,packet,coord,env,w,streams,sections,coast


def build(p,m,x,o,f,g,packet,coord,env,w,streams,sections,coast):
    from tiles import components
    dry,water=w['pairs'].T//SLOTS
    access=components((x['z']>0)&(o['wetFraction'][-1]==0),p.i,p.j)
    require(np.array_equal(access[dry],w['access']) and np.array_equal(coord['sea'][water],w['sea']),'location')
    sizes=np.bincount(access[access>=0])
    t=SimpleNamespace(portToken=w['pairs'],liquid=x['z']<=0,coastDistance=w['km'])
    spatial,km=geometry(p,t)
    require(content(dict(km=km))==sections['measure'] and spatial==sections['spatial'],'geometric source')
    top=profile(x,w,km)
    field=shape(p,coord['sea'],dry,water)
    flow=circulation(m,f,g,coast,water,dry)
    climate=inputs(p,x,o)
    sea={r['seaRegionId']:r for r in env['groups']['seaRegions']}
    weather=dict(meanTemperatureBias=climate['temperature'][water],meanHumidityBias=climate['humidity'][water],
                 meanSeasonalityBias=climate['seasonality'][water],bankWetness=climate['humidity'][dry],
                 bankCold=1.-climate['temperature'][dry])
    require(all(v.shape==km.shape and np.isfinite(v).all() and (v>=0).all() and (v<=1).all()
                for v in [*field.values(),*flow.values(),*weather.values()]),'profile domains')
    raw={**top,**field,**flow,**weather}
    main={int(row['continentId'].split('_')[1]) for row in env['groups']['continents']}
    rows=summarize(packet,coord,raw,w,sea,sections,sizes,main)
    by={r['coastalNodeId']:r for r in rows}
    for r in streams['mouths']:
        require(by[r['coast']]['seaRegionId']==r['sea'],'outlet belongs to other water')
    return raw,rows


def scan(out,p,row,source,record,front,mouth):
    base,*context=read_surface(out,p,row,source,record,front,mouth)
    raw,entries=build(p,*context)
    s=row['seed']
    stamp=dict(mode=row['mode'],origin=row['origin'],seed=s,steps=row['steps'],clock=row['clock'],
               input=source['input'],coast=record['sha'],front=front['sha'],mouth=mouth['sha'],
               measure=content(raw),version=VERSION)
    save(str(base/f'{s}-physics.npz'),**raw)
    receipt=put(base/f'{s}-physics.json',dict(**stamp,entries=entries))
    summary={k:dict(min=float(v.min()),max=float(v.max()),mean=float(np.average(v,weights=raw['km'])))
             for k,v in raw.items()}
    edge={str(d):sum(r['shelf'][str(d)]['edge'] for r in entries) for d in INTERVALS}
    print(s,row['mode'],len(entries),len(raw['km']),edge,file=sys.stderr,flush=True)
    return dict(**stamp,sha=receipt,records=len(entries),pairs=len(raw['km']),ranges=summary,
                belowHistoricalMask=edge,seaEnclosed=sum(r['waterType']=='inland_component' for r in entries))


def collection():
    return list(zip(states(),read(E/'environments.json'),read(E/'environment-shores.json'),
                    read(E/'coast-clock.json')['states'],read(E/'coast-outlets.json'),strict=True))


if __name__=='__main__':
    out=Path(sys.argv[1])
    p=Planet()
    cases=collection()
    print(json.dumps([scan(out,p,*cases[j]) for j in (list(map(int,sys.argv[2:])) or range(len(cases)))],
                     indent=1,allow_nan=False))
