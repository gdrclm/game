"""Independent address support for bodies, sectors, zones and island groups."""
from pathlib import Path
import numpy as np
import json,sys,base64
from route_state import load,cases,Planet,PRIMARY,bind,content,fingerprint,E,require,read,received,N
from physical_access import read_access
from water_support import contact
from environment_join import put

VERSION='lab-site-resource-1'


def dry_gaps(dry,local):
    """Longest uninterrupted exposed gap and contact. No wrapping across years."""
    if dry.dtype!=bool or local.dtype!=bool or dry.shape!=local.shape or dry.ndim!=2 or (local&~dry).any():
        raise ValueError('incompatible site or time')
    best=np.zeros((3,dry.shape[1]),np.int32)
    openGap=np.zeros_like(best[0])
    duration=np.zeros_like(best[0])
    for exposed,wet in zip(dry,local,strict=True):
        best[2]+=wet&(duration==0)
        duration=(duration+1)*wet
        openGap=(openGap+1)*(exposed&~wet)
        np.maximum(best[0],openGap,out=best[0])
        np.maximum(best[1],duration,out=best[1])
    return best


def windows(s,f,ids,reference):
    data=f['tick']
    n=s.n
    clear=s.calendar[:,ids]
    out=np.zeros((3,len(ids)),np.int32)
    table={}; bank=[]; renewed=[]
    def pack(v):
        for bits in np.packbits(v.T,axis=1,bitorder='little'):
            key=base64.b64encode(bits).decode()
            yield table.setdefault(key,len(table))
    # Local lake banks and discharge above the no-replenishment bound.
    # This implementation samples four actual neighbours independently of the basin aggregate.
    def series(channel,idx):
        return ((data[:,channel,idx//8]>>(idx[None,:]%8).astype(np.uint8))&1).astype(bool)
    for i in range(0,len(ids),512):
        sl=slice(i,i+512)
        h=ids[sl]
        near=np.zeros_like(clear[:,sl])
        for neighbor in s.p.neighbors[h].T:
            near|=series(3,neighbor)
        local=near&clear[:,sl]
        current=clear[:,sl]&series(5,h)
        joined=local|current
        bank.extend(pack(local))
        renewed.extend(pack(current))
        require(np.array_equal(joined.reshape(4,n,-1).sum(1),reference[:,h]),'out of phase local water')
        out[:,sl]=dry_gaps(clear[:,sl],joined)
    return dict(zip(('dryGap','localRun','onsets'),out,strict=True)),dict(pages=list(table),bank=bank,renewed=renewed)


def source(s,out):
    row,env,shore,physical=cases()[s.meta['i']][0][0]
    m,x,obs,_,f,_,proof=bind(s.p,out,row)
    rec=read(s.base/f'{s.s}-access.json')
    require(fingerprint(rec)==env['certificate']['access'] and env['origin']==s.meta['origin']
        and content(f)==s.meta['clock'] and m['steps']==s.n and m['seed']==s.s,'different site history')
    a=read_access(out,row,rec)
    water=received(s.base,s.s,'water',env['support'])
    orig=next(v for v in read(E/'route-origins.json') if v['i']==s.meta['i'])
    sectors=received(s.base,s.s,'origins',orig['sha'])
    require(all(sectors[k]==v for k,v in s.meta.items()) and water['activity']==fingerprint(rec)
        and water['physical']==row['origin'] and water['steps']==s.n
        and water['areaM2']==s.p.area and water['dt']==m['forcing']['seconds']
        and water['coordinates']==env['coordinates']==s.meta['coordinates'],'bad spatial receipt')
    tag=dict(**s.meta,version=VERSION,steps=s.n,areaM2=s.p.area,dt=water['dt'],
        access=water['activity'],support=env['support'],sectors=orig['sha'])
    return tag,x,obs,f,a,water,sectors


def fields(s,x,obs,f,a):
    land=x['z']>0
    above=np.flatnonzero(land)
    banked=contact(s.p,land,f['tick'],s.n,a)
    require(np.array_equal(land,~s.t.liquid) and
        np.array_equal(a['dry'][:,land],s.calendar[:,land].reshape(4,s.n,-1).sum(1)),'dry clock')
    for key in ('network','newPath'):
        v=a[key+'Km']
        require(np.array_equal(np.isfinite(v),a[key]>0) and np.all(v>=0),'absent cost')
    path=lambda key:np.multiply(a[key+'Km'],a[key],out=np.zeros_like(a[key+'Km']),where=a[key]>0)
    phys={k:v[8:]for k,v in obs.items()}
    D,E=phys['airDeficit'],phys['evap']
    film,lake=phys['filmEvap'],phys['lakeEvap']
    require((D>=E).all() and (E>=0).all() and (film>=0).all() and (lake>=0).all(),'liquid exchange')
    np.testing.assert_allclose((film+lake)[:,land],E[:,land],atol=0.,rtol=1.e-12)
    # Only these terminal discharges leave the entire dry body. Internal channel mass
    # is retained at the individual address, never pooled over successive faces.
    ends=(x['down']>=0)&(x['z'][x['down']]<=0)&land
    for z,b,k in [('warmDryKgM2','warmDryOut','movement'),('supportedKgM2','warmDryRenewed','newLocal')]:
        require(np.array_equal(a[z],f[b]) and np.array_equal(a[z]>0,a[k]>0),'outflow attribution')
    values=dict(dry=a['dry'],anyLocal=a['local'],locallyBacked=banked,bank=a['direct'],
        renewed=a['newLocal'],paths=a['network'],newPaths=a['newPath'],flowing=a['movement'],
        pathKmTicks=path('network'),newKmTicks=path('newPath'),opportunity=D,exchanged=E,
        film=film,lake=lake,rain=phys['rain'],thaw=phys['melt'],snowEnd=phys['snow'],
        flooded=phys['inundated'],snowfall=phys['snowfall'],sublimated=phys['sublimation'],
        channel=a['warmDryKgM2'],refill=a['supportedKgM2'],
        exit=np.where(ends,phys['terminal'],0.),exitWarm=np.where(ends,a['warmDryKgM2'],0.),
        exitRenewed=np.where(ends,a['supportedKgM2'],0.))
    for k,v in values.items():
        require(v.shape==(4,N) and np.isfinite(v).all() and (v>=0).all(),k)
    require(np.all((a['newLocal']<=banked)&(banked<=a['local'])&(a['local']<=a['network'])
        &(a['newPath']<=a['network'])&(a['network']<=a['dry'])),'invalid overlap')
    return above,{k:v[:,land].T.copy() for k,v in values.items()},*windows(s,f,above,banked)


def reconcile(s,ids,values,water,origins):
    drainage=s.coord['drainage'][ids]
    regions,inv,count=np.unique(drainage,return_inverse=True,return_counts=True)
    basins={v['id']:v for v in water['rows']}
    require(len(regions)==len(basins)==len(water['rows']),'incomplete basin set')
    ordered=[basins['drain_'+str(k)]for k in regions]
    require(np.array_equal(count,[r['cells']for r in ordered]),'basin geometry')
    D,E=values['opportunity'],values['exchanged']
    live=D>0
    exposed=live&(values['flooded']==0)
    lack=np.maximum(0.,D-(values['rain']+values['thaw']))
    v=dict(**values,positive=live,exposed=exposed,unmet=np.divide(D-E,D,out=np.zeros_like(D),where=live),
        drought=np.divide(lack,D,out=np.zeros_like(D),where=exposed))
    for key in ordered[0].keys()-{'id','cells','variation'}:
        totals=np.array([np.bincount(inv,t) for t in v[key].T]).T
        require(np.array_equal(totals,[r[key] for r in ordered]),'mismatched '+key)
    dryFraction=values['dry'].sum(1)/(4*s.n)
    variation=np.bincount(inv,4*(1-dryFraction)*(1-(1-dryFraction)))/count
    require(np.array_equal(variation,[r['variation']for r in ordered]),'flooded fraction')
    sectors=np.full(N,-1,dtype=int)
    for j,c in enumerate(origins['cores']):
        h=c['cells']
        require(c['index']==j and len(set(h))==len(h) and c['cell'] in h and np.all(sectors[h]<0)
            and np.all(s.t.body[h]==c['body']) and np.all(s.t.access[h]==c['access']),'bad partition')
        sectors[h]=j
    present=np.isin(s.t.access,s.hubs)
    require(np.array_equal(s.t.access>=0,s.t.clear) and np.array_equal(sectors>=0,present)
        and not np.isin(s.t.access[s.t.clear&~present],s.t.hinterland).any(),'sector support')
    return sectors[ids]


def make(s,out):
    tag,x,o,f,a,w,h=source(s,out)
    ids,values,years,masks=fields(s,x,o,f,a)
    sectors=reconcile(s,ids,values,w,h)
    data={k:v.tolist() for k,v in {**values,**years}.items()}
    item=dict(**tag,masks=masks,cells=ids.tolist(),sector=sectors.tolist(),clearId=s.t.access[ids].tolist(),body=s.t.body[ids].tolist(),
        drainage=s.coord['drainage'][ids].tolist(),data=data)
    local=values['locallyBacked']
    active=values['opportunity']>0
    ground=values['flooded']==0
    dt=tag['dt']
    summary=dict(land=len(ids),centers=len(h['cores']),basins=len(w['rows']),endFlooded=int((s.t.access[ids]<0).sum()),
        enclosed=int(((sectors<0)&s.t.clear[ids]).sum()),
        inlandGroups=int(len(set(s.t.access[ids][(sectors<0)&s.t.clear[ids]]))),
        intermittentlyDry=int(((s.t.access[ids]<0)&(values['dry'].sum(1)>0)).sum()),
        soilOnly=int(ground.sum()),exposed=int((ground&active).sum()),everLocal=int((local.sum(1)>0).sum()),
        backedTicks=int(local.sum()),intermittent=int((years['onsets']>1).sum()),
        noExchange=int((ground&active&(values['film']==0)).sum()),noOpportunity=int((ground&~active).sum()),
        gapDays=float(years['dryGap'].mean()*dt/86400),withEvidence=int((values['refill'].sum(1)>0).sum()))
    result=dict(**tag,patterns=len(masks['pages']),fields=content({**values,**years}),sha=put(s.base/f'{s.s}-site.json',item),**summary)
    print(s.s,summary,file=sys.stderr,flush=True)
    return result


if __name__=='__main__':
    out=Path(sys.argv[1])
    p=Planet()
    print(json.dumps([make(load(out,p,j),out) for j in (tuple(map(int,sys.argv[2:])) or PRIMARY)],indent=1,allow_nan=False))
