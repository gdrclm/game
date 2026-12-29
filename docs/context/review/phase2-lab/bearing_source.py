"""Use the span on which elevation is actually supported. Keep measured fine positions and distances."""
from pathlib import Path
import numpy as np
import sys
import json
from ground import E,read,read_solid,Planet,fingerprint
from pin import KM
from sphere import xyz,arc
from coast_metric import across,coordinates,check_macro,SLOTS
from physical_access import content,unpack
from coast_clock import stored_clock
from shore_join import verify_ports
from coast_physics import profile,received,collection,put,require
from simulation import save

VERSION='lab-spherical-approach-2'


def measure(p,x,w):
    pairs=w['pairs']
    if pairs.ndim!=2 or pairs.shape[1]!=2 or not len(pairs):
        raise ValueError('invalid shore')
    cells=pairs[:,0]//SLOTS
    j,d=np.nonzero(across(p,pairs[:,0])==pairs[:,1,None])
    counts=np.bincount(cells[j]*4+d,minlength=p.neighbors.size)
    want=(x['z'][:,None]>0)&(x['z'][p.neighbors]<=0)
    if not np.array_equal(counts.reshape(want.shape),want*8):
        raise ValueError('incomplete or misdirected interface')
    description,length=check_macro(p,pairs,4)
    a,b=pairs.T//SLOTS
    if not ((x['z'][a]>0).all() and (x['z'][b]<=0).all()):
        raise ValueError('inverted shoreline')
    u,v=(xyz(*coordinates(key)) for key in pairs.T)
    distance=arc(u,v)/1000.
    if not np.array_equal(distance,w['km']):
        raise ValueError('altered landing distance')
    raw=profile(x,w,length)
    parentDistance=arc(p.xyz[a],p.xyz[b])/1000.
    h=(x['z'][a]-x['z'][b])*KM
    if not np.isfinite(parentDistance+h).all() or np.any((h<=0)|(parentDistance<=0)):
        raise ValueError('unsupported span')
    grade=h/parentDistance
    return dict(pairs=pairs,km=length,distance=distance,parentDistance=parentDistance,
                parentDrop=h,parentSlope=grade,roughness=grade/np.hypot(grade,1.),
                reconstructedSlope=raw['slope'],reconstructedRoughness=raw['hazardRoughness']),description


def anchor(w,row,h):
    ids=np.asarray(row['rows'])
    grade=h['parentSlope']
    # Parent supports, then actual crossing length, then a stable directed address.
    j=np.lexsort((w['pairs'][ids,1],w['pairs'][ids,0],w['km'][ids],grade[ids]))
    i=int(ids[j[0]])
    a,b=w['pairs'][i].tolist()
    samples=ids[grade[ids]==grade[i]]
    primary=w['pairs'][samples]//SLOTS
    assert np.all(grade[i]<=grade[ids]) and np.all(w['km'][i]<=w['km'][samples])
    q=dict(index=i,tokens=[a,b],value=float(grade[i]),km=float(w['km'][i]),
            land=a//SLOTS,water=b//SLOTS)
    return q,dict(pairs=len(samples),parents=len(np.unique(primary,axis=0)))


def remap(out,p,row,env,source,physics,*,prior=None):
    s=row['seed']
    base,packet,g,w,coord=stored_clock(out,source,env)
    m,x=read_solid(out,s)
    require(fingerprint(m)==row['surface']==env['certificate']['stone'],'physical source')
    before=received(base,s,'physics',physics['sha'])
    raw=unpack(base/f'{s}-physics.npz')
    require(before['coast']==source['sha'] and before['origin']==row['origin'] and
        before['clock']==row['clock'] and before['measure']==content(raw),'different observed profile')
    verify_ports(packet['coastContacts'],w)
    h,scope=measure(p,x,w)
    assert np.array_equal(raw['km'],h['km'])
    assert np.array_equal(raw['slope'],h['reconstructedSlope'])
    assert np.allclose(raw['hazardRoughness'],h['reconstructedRoughness'],rtol=0.,atol=1.e-14)
    signature=content(h)
    if prior is not None:
        assert signature==prior
    assert np.array_equal(g['contacts'][g['link'],:2],w['pairs']//SLOTS)
    carrier=[]
    pairs=0
    links=[]
    moved={k:0 for k in ('token','bank','pair','rock','wasClosed','nowClosed','sameParent','ties')}
    for a,v in zip(packet['coastContacts'],before['entries'],strict=True):
        assert a['coastalNodeId']==v['coastalNodeId'] and a['leastSlope']==v['bank']
        j=np.array(a['rows'])
        b,tie=anchor(w,a,h)
        c=a['leastSlope']
        weights=h['km'][j]
        assert np.isclose(weights.sum(),v['km'])
        def avg(key):
            return float(np.average(h[key][j],weights=weights))
        for key,t in (('slope','reconstructedSlope'),('hazardRoughness','reconstructedRoughness')):
            assert np.isclose(v['values'][key],avg(t),rtol=0.,atol=1.e-13)
        values={**v['values'],'slope':avg('parentSlope'),'hazardRoughness':avg('roughness')}
        body='relief_'+str(coord['rock'][b['land']])
        assert body in a['reliefRegionIds'] and b['index'] in j
        carrier.append({**v,'values':values,'bank':b,'reliefRegionId':body})
        def opened(i):
            return int(((g['signals'][g['link'][i]]&1)>0).sum())
        link=dict(id=v['coastalNodeId'],before=c,after=b,tie=tie,was=opened(c['index']),now=opened(b['index']),
                  beforeGrade=v['values']['slope'],grade=values['slope'],
                  previous=v['values']['hazardRoughness'],updated=values['hazardRoughness'])
        links.append(link)
        same=(b['land'],b['water'])==(c['land'],c['water'])
        moved['token']+=b['tokens']!=c['tokens']
        moved['bank']+=b['land']!=c['land']
        moved['pair']+=not same
        moved['sameParent']+=same and b['tokens']!=c['tokens']
        moved['rock']+=body!=v['reliefRegionId']
        moved['wasClosed']+=link['was']==0
        moved['nowClosed']+=link['now']==0
        moved['ties']+=tie['parents']>1
        pairs+=len(j)
    assert pairs==len(h['pairs']) and moved['pair']+moved['sameParent']==moved['token']
    doc=dict(seed=s,origin=row['origin'],version=VERSION,mode=row['mode'],input=env['input'],
           surface=row['surface'],profiles=physics['sha'],coast=source['sha'],bank=source['source'],
           clock=row['clock'],measure=signature,mouth=before['mouth'],front=before['front'])
    save(str(base/f'{s}-bearing.npz'),**h)
    receipt=put(base/f'{s}-bearing.json',dict(**doc,entries=carrier,comparison=links))
    assert content(unpack(base/f'{s}-bearing.npz'))==signature
    risks=[v for v in links if v['now']==0]
    print(s,row['mode'],len(links),moved,file=sys.stderr,flush=True)
    return dict(**doc,sha=receipt,records=len(links),pairs=pairs,moved=moved,scope=scope,
           closed=[t['id'] for t in risks],extreme=max(links,key=lambda v:abs(v['updated']-v['previous'])))


def sources():
    cases=[(r,e,s,k) for (r,e,s,f,m),k in zip(collection(),read(E/'coast-physics.json'),strict=True)]
    return cases+[(r,t['environment'],t['shores'],t['physics']) for r,t in
                  zip(read(E/'marine-column.json'),read(E/'marine-cascades.json'),strict=True)]


def collect(out,ids):
    p=Planet()
    cases=sources()
    results=[]
    for i in ids:
        case=cases[i]
        key=case[0]['surface']
        prior=next((x['measure'] for x in results if x['surface']==key),None)
        r=remap(out,p,*case,prior=prior)
        results.append(r)
    return results


if __name__=='__main__':
    out=Path(sys.argv[1])
    ids=list(map(int,sys.argv[2:])) or range(len(sources()))
    print(json.dumps(collect(out,ids),allow_nan=False,indent=1))
