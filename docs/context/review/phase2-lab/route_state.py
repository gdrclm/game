"""One source for all eligible transfer edges. Preserves physical addresses and measured clocks."""
from pathlib import Path
from types import SimpleNamespace
import numpy as np
from weather_source import initial
from extended_weather import cases as extra
from physical_access import E,read,Planet,bind,content,unpack,fingerprint
from coast_clock import stored_clock
from coast_physics import received,require
from roots import active
from tiles import N,surface
from approach_run import contraction
from shore_join import verify_ports
from bands4 import inputs

FIRST=(5,6)
EXTENDED=(10,11)
PRIMARY=FIRST+EXTENDED


def cases():
    regs=read(E/'weather-checks.json')+[x['result'] for x in read(E/'extended-records.json')]
    sources=read(E/'weather-source.json')+read(E/'extended-weather.json')
    r={**initial(),**extra()}
    return {q['i']:(r[q['i']],q,e['proof']) for q,e in zip(sources,regs,strict=True) if q['i']==e['i']}


def seal(state,name):
    # A running candidate can consume only its own previous stage. A missing
    # dependency in this branch is a hard error, never a lookup in a cohort.
    if hasattr(state,'generated'):
        item=state.generated[name]
        require(item['seed']==state.s and item['i']==state.meta['i'],'foreign route receipt')
        return item
    return next(v for v in read(E/(name+'.json')) if v['i']==state.meta['i'])


def load(out,p,index,*,measured=None):
    item=cases()[index] if measured is None else measured
    ((row,env,shore,physical),seal,wind),q,check=item
    require(q['i']==index,'mismatched physical record key')
    m,x,o,_,f,_,_=bind(p,out,row)
    s=m['seed']
    base,packet,g,bank,coord=stored_clock(out,shore,env)
    before=received(base,s,'bearing',seal['sha'])
    bearing=unpack(base/f'{s}-bearing.npz')
    require(content(f)==row['clock']==seal['clock'] and seal['measure']==content(bearing)
            and row['surface']==env['certificate']['stone'] and physical['sha']==seal['profiles']
            and np.array_equal(bank['pairs'],bearing['pairs']),'wrong chronology or geometry')
    weather=received(base,s,'weather',q['sha'])
    draft=received(base,s,'weather-records',check['sha'])
    require(check['source']==q['sha'] and q['wind']==wind['load']
            and q['origin']==row['origin']==check['origin'] and q['mode']==row['mode']
            and q['bearing']==seal['sha'] and q['state']==env['input'] and
            all(weather[k]==v==check[k]==q[k] for k,v in draft.items() if k in q),'wrong cell history')
    ground=received(base,s,'environment',env['input'])
    kin=read(out/f'{s}-kinship.json')
    require(fingerprint(kin)==env['certificate']['kinship'] and kin['seed']==s,'wrong geology')
    t=surface(p,x,o)
    contraction(t,p)
    require(np.array_equal(coord['body'],t.body) and np.array_equal(coord['sea'],t.sea),'mask')
    moment=active(f['tick'],t.liquid)
    require(len(moment)==4*m['steps'] and np.array_equal(moment[-1,~t.liquid],t.clear[~t.liquid]),'final dry mask')
    verify_ports(packet['coastContacts'],bank)
    require(not t.flooded and np.array_equal(t.portToken,bank['pairs']) and np.array_equal(g['contacts'][g['link'],:2],
            bank['pairs']//64),'shore')
    ids=np.full(len(t.bank),-1,dtype=int)
    for j,(v,h,k) in enumerate(zip(packet['coastContacts'],before['entries'],draft['coastalOpportunityMap'],strict=True)):
        rg=np.asarray(v['rows'])
        require((ids[rg]==-1).all() and h['coastalNodeId']==v['coastalNodeId']==k['coastalNodeId']
               and h['bank']['tokens']==k['landingTokens'] and h['access']==v['sourceAccess'],'contact table')
        ids[rg]=j
    require((ids>=0).all(),'unowned port')
    roots=g['root']
    hubs=np.flatnonzero(roots>=0)
    deep=roots[hubs]
    require(np.array_equal(np.unique(t.hinterland),hubs) and
            np.array_equal(t.access[t.parent[deep]],hubs),'incomplete core coverage')
    dry=~t.liquid
    stress=np.array(draft['stress'],float)
    decay=np.array(draft['decay'],float)
    storm=np.array(weather['storm'])
    clim=inputs(p,x,o)
    require(np.array_equal(np.isfinite(stress),dry) and np.array_equal(np.isfinite(decay),dry)
            and np.all((storm>=0)&(storm<=1)),'unaligned weather')
    meta=dict(seed=s,i=index,origin=row['origin'],mode=row['mode'],bank=shore['sha'],clock=row['clock'],
        stone=row['surface'],weather=check['sha'],pressure=check['records'],channels=q['sha'],
        measure=seal['sha'],active=content(dict(active=moment)),coordinates=env['coordinates'])
    return SimpleNamespace(p=p,t=t,kin=kin,source=item,base=base,s=s,n=m['steps'],calendar=moment,packet=packet,
        coord=coord,coast=g,bearing=bearing,profiles=before['entries'],groups=ground['groups'],slots=ids,
        z=x['z'],down=x['down'],runoff=o['runoff'][8:],humidity=clim['humidity'],temperature=clim['temperature'],
        weather=draft,storm=storm,stress=stress,decay=decay,seasonality=clim['seasonality'],meta=meta,
        hubs=hubs,deep=deep,ids=t.parent[deep],bodies=t.body[t.parent[deep]],mesh=p.hash)
