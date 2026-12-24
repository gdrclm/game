"""Measured freshwater and stable physical inputs to a versioned laboratory interpretation."""
from pathlib import Path
import sys
import json
from hashlib import sha256
import subprocess
import numpy as np
from lab5 import VERSION,HOME
from ledger5 import content
from certified5 import frozen
from proof4 import fingerprint,read,unpack
from simulation import save,emit,Planet,N,DAY
from tiles import surface
from terrain4 import ribbon,make,water,partition
from bands4 import inputs
from local5 import FIELDS
from certify_links5 import load_bound

REV='atlas5-water-source-1'


def stock(x):
    return float(np.sum(x,dtype=float))


def values(sites,n,dt,area,access,a,wide):
    if (len(sites)==0 or not np.isfinite(dt) or dt<=0 or n<2 or area<=0 or
            not np.isclose(dt*n,90*DAY,rtol=0.,atol=1.e-8)):
        raise ValueError('invalid support')
    dry,local,path,flow,bank=[access[k][:,sites] for k in ('dry','local','network','movement','direct')]
    if (np.any((local<0)|(dry>n)|(local>dry)|(path<local)|(path>dry)) or
            np.any((flow<0)|(bank<0)|(local<flow)|(local<bank)|(local>flow+bank))):
        raise ValueError('false dry access')
    never=~wide[sites]
    def local_sum(key):
        return a[key][sites]
    demand=local_sum('airDeficit')
    evap=local_sum('evap')
    rain=local_sum('rain')
    thaw=local_sum('melt')
    snow=local_sum('snow')
    if not all(np.isfinite(v).all() and np.all(v>=0.) for v in (demand,evap,rain,thaw,snow)):
        raise ValueError('invalid freshwater source')
    if np.any((evap-demand)>4.e-8) or np.any((demand==0)&(evap>0)):
        raise ValueError('evaporation budget')
    # No liquid may be spent twice. Rain excludes snow; only released melt enters as a flux.
    incoming=rain+thaw
    lack=np.maximum(demand-incoming,0.)
    seen=path>0
    lengths=access['networkKm'][:,sites]
    if not np.array_equal(seen,np.isfinite(lengths)) or np.any(lengths[seen]<0):
        raise ValueError('route without a source')
    d=stock(dry)
    f=1.-dry.sum(0)/(4*n)
    return dict(cells=len(sites),areaM2=area*len(sites),stepSeconds=dt,steps=4*n,
            dryCellSeconds=d*dt,localSeconds=stock(local)*dt,reachableSeconds=stock(path)*dt,
            bankSeconds=stock(bank)*dt,flowSeconds=stock(flow)*dt,footprintM2S=d*dt*area,
            meanReachKm=(float(np.average(lengths[seen],weights=path[seen])) if seen.any() else None),
            exchangedKg=stock(evap)*area,opportunityKg=stock(demand)*area,
            exposedOpportunityKg=stock(demand[never])*area,shortfallKg=stock(lack[never])*area,
            exposedRainKg=stock(rain[never])*area,exposedThawKg=stock(thaw[never])*area,
            coldEndKg=stock(snow)*area,permanentLand=int(never.sum()),
            varyingLakeCells=int(np.sum((f>0)&(f<1))),lakeVariation=float(np.mean(4*f*(1-f))),
            wetMean=float(f.mean()),outletKg=stock(local_sum('terminal'))*area,
            outletWarmKg=stock(local_sum('outWarm'))*area,renewalWarmKg=stock(local_sum('outNew'))*area)


def hydrology(m,x,o,access,ids,priors):
    n=m['steps']
    a={k:o[k][8:].sum(0) for k in ('airDeficit','evap','rain','melt','terminal')}
    a['snow']=o['snow'][-1]
    direct=(x['down']>=0)&(x['z'][x['down']]<=0)
    a['outWarm']=np.where(direct,access['warmDryKgM2'].sum(0),0.)
    a['outNew']=np.where(direct,access['supportedKgM2'].sum(0),0.)
    assert np.all((a['outNew']<=a['outWarm'])&(a['outWarm']<=a['terminal']))
    wide=o['inundated'][8:].any(0)
    groups=partition(ids)
    assert np.array_equal(x['z']>0,ids>=0)
    out=[]
    for (anchor,sites),row in zip(groups.items(),priors,strict=True):
        assert row['id']=='drain_'+str(anchor) and row['size']==len(sites)
        assert np.all(x['basins'][sites]==row['outlet'])
        evidence=values(sites,n,m['forcing']['seconds'],m['area'],access,a,wide)
        assert row['terminalKg']==evidence['outletKg']
        out.append(dict(id=row['id'],outlet=row['outlet'],**evidence))
    assert np.isclose(sum(row['outletKg'] for row in out),stock(a['terminal'])*m['area'],rtol=1.e-12)
    return out


def projection(p,q,record,certificate):
    m,x,o,w,_=frozen(p,q,record)
    s=m['seed']
    if not (certificate['seed']==s and certificate['origin']==record['id']):
        raise ValueError('unsupported origin')
    name=str(s)
    root=lambda area:q/area/m['mode']
    def fetch(area,tag):
        v=read(root(area)/(name+'.json'))
        if v['seed']!=s or fingerprint(v)!=certificate[tag]:
            raise ValueError('different '+area+' evidence')
        return v
    fresh=fetch('access','access')
    access=unpack(root('access')/(name+'.npz'))
    if content(access)!=fresh['fields'] or fresh['source']!=record['id']:
        raise ValueError('foreign water allocation')
    climate=read(root('local')/(name+'.json'))
    local=unpack(root('local')/(name+'.npz'))
    assert climate['physical']==record['id'] and climate['data']==content(local) and climate['fields']==FIELDS
    road=root('network')
    net=read(road/f'{s}-summary.json')
    assert net['physical']==record['id'] and fingerprint(net)==certificate['survey']
    cases=load_bound(road,s,'cuts',net['inventory'])
    kin=load_bound(road,s,'identity',cases['certificate'])
    lanes=load_bound(road,s,'linked',net['linked']['evidence'])
    schedule=fetch('sailing','times')
    assert schedule['physical']==record['id'] and schedule['clock']==certificate['ledger']==fresh['clock']
    assert fetch('witness','alternative')['time']==certificate['times']
    t=surface(p,x,o)
    rock,mask,bands,measurements,summary=ribbon(p,t,x,o,inputs(p,x,o))
    assert np.array_equal(mask,local['band']) and len(bands)==len(local['mean'])
    rec,mountains,axes=make(p,x,t,kin,rock,mask,m)
    familiar=dict(duty=access['effectiveFraction'],allDays=np.where(
        (access['network']==m['steps']).all(0),access['networkKm'].mean(0),np.inf))
    ids,rows,priors=water(p,t,x,o,m,rock,mask,mountains,familiar)
    evidence=hydrology(m,x,o,access,ids,priors)
    # Retain only conditional controls from the linked survey; an available path
    # is not an operational route, and a physical body is not a strategic role.
    chokes=lanes['owner']['chokepoints']
    assert all(v['adjacentRegions']==['sea_'+str(t.ocean)] for v in chokes)
    rec.update(macroSeed=m['streams']['macroGeographySeed'],version=VERSION,
        worldBounds=dict(width=256,height=128),climateBands=bands,riverBasins=rows,chokepoints=chokes,
        archipelagoRegions=[],strategicRegions=[],macroRoutes=[],isolatedZones=[],coastalOpportunityMap=[])
    dest=root('projection')
    dest.mkdir(exist_ok=True,parents=True)
    table=dict(climate=mask,rock=rock,drainage=ids,sea=t.sea,body=t.body)
    save(dest/f'{s}-addresses.npz',**table)
    regions=[dict(id='band_'+str(anchor),count=int(n),mean=v.tolist()) for anchor,n,v in zip(
                   local['anchors'],local['areaCells'],local['mean'],strict=True)]
    src=dict(version=VERSION,revision=REV,seed=s,physical=fingerprint(m),certificate=certificate,
        fields=FIELDS,coordinates=content(table),local=climate['data'],coverage=N,
        axes=axes,streams=m['streams'],regions=regions,water=evidence,groups=rec)
    file=dest/f'{s}-input.json'
    emit(file,src)
    digest=sha256(file.read_bytes()).hexdigest()
    result=json.loads(subprocess.check_output(['node',HOME/'strict5.cjs',file,digest]))
    report=result['report']
    assert report['seed']==s and report['input']==digest and report['physical']==record['id']
    emit(dest/f'{s}-result.json',result)
    emit(dest/f'{s}.json',report)
    return report


if __name__=='__main__':
    q=Path(sys.argv[1])
    records=read(Path(sys.argv[2]))
    evidence=read(Path(sys.argv[3]))
    p=Planet()
    for r,proof in zip(records,evidence,strict=True):
        report=projection(p,q,r,proof)
        print(report['seed'],report['water']['records'],report['gate']['issues'],flush=True)
