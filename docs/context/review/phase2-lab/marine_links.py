"""Join measured components and cut banks to the actual visited addresses in traversal order."""
from hashlib import sha256
from pathlib import Path
from types import SimpleNamespace
import sys
import json
import numpy as np
from approach_verify import row
from roots import fingerprint,read
from ledger5 import content
from water_support import read_geometry
from sailing5 import candidate_path
from simulation import emit,digest
from proof4 import unpack
from shore_join import shape
from links5 import windows


def require(ok,field):
    if not ok:
        raise ValueError('incompatible '+field)


def parent(t):
    return np.where(t<0,-1-t,t//64)


def grouped(items):
    return {(r['sea'],a):r['id'] for r in items for a in r['members']}


def cuts(data,mesh,by_area,paths):
    records=data['owner']
    by_cut={v['id']:v for v in data['report']}
    by_pair={n:k for k,n in records['links']}
    by_route={t['routeId']:t for t in records['candidateRoutes']}
    active={v['id'] for v in records['diagnostics'] if v['independent']}
    require(len(by_pair)==len(records['links']) and set(by_pair)==active,'cut links')
    groups=[]
    for corridor in records['macroCorridors']:
        k=corridor['sourcePassageId']
        report=by_cut[k]
        names=[]
        h=data['input']['sea']
        banks=report['banks']
        water=report['block']
        bodies=mesh['body'][banks]
        require(len(banks)==2 and len(water)>0 and (bodies>=0).all() and (mesh['sea'][water]==h).all(),
                'transect')
        cl=next(u for u in data['closures'] if u['id']==k)
        require(cl['permitted'] and cl['cell'] in water and report['type']==cl['type'],'passage')
        for sample in corridor['dependenceSampleRows']:
            rid=sample['routeId']
            current=by_route[rid]
            touched=[key for key in current['edgePathIds'] if key in cl['edges']]
            require(touched and all(np.any(np.isin(parent(paths[j]),water)) for j in touched),'closure path')
            blocked=sample['blockedWithoutCorridor']
            old=current['totalRouteCost']
            new=sample['alternativeRouteCost']
            changed=blocked or new>old
            require((blocked==(new is None)) and
                    (not blocked or sample['alternativeEdgePathIds'] is None),'alternative')
            if changed:
                names.append(rid)
        require(names and len(set(names))==len(names),'empty effect')
        local=sorted({by_area[h,int(b)] for b in bodies if (h,int(b)) in by_area})
        groups.append(dict(id=by_pair[k],source=k,banks=banks,area=bodies.tolist(),passage=water,
                           type=cl['type'],sea=h,local=local,affected=sorted(names)))
    require({v['source'] for v in groups}==active and
            {v['id'] for v in groups}=={v['chokepointId'] for v in records['chokepoints']},'corridors')
    return groups


def line(ids,h,mesh,local,active,route,ends):
    at=parent(ids)
    sea=mesh['sea'][at]
    body=mesh['body'][at]
    dry=body>=0
    require(len(at)>=3 and dry[0] and dry[-1] and np.all(sea[~dry]==h),'land-water transfer')
    ports=np.flatnonzero(dry[1:]!=dry[:-1])
    require(len(ports)==route['changes']==len(ends['ports']),'number of landings')
    pairs=np.column_stack([ids[ports],ids[ports+1]])
    pairs[~dry[ports]]=pairs[~dry[ports],::-1]
    require(np.array_equal(pairs,ends['pairs']),'port orientation')
    landing=sorted({local[h,int(b)] for b in body[dry] if (h,int(b)) in local})
    require(landing==ends['local'],'group assigned from a different coast')
    rid=route['routeId']
    visits=[]
    for k in np.flatnonzero(dry):
        a,b,d=body[k],mesh['rock'][at[k]],mesh['drainage'][at[k]]
        visits.append((int(k),'relief_'+str(b)))
        visits.append((int(k),'drain_'+str(d)))
    for k in np.flatnonzero(~dry):
        visits.append((int(k),'sea_'+str(h)))
    implicated=[]
    penalty=[]
    for cut in active:
        if rid not in cut['affected']:
            continue
        overlap=np.flatnonzero(np.isin(at,cut['passage']))
        require(len(overlap)>0,'off-path passage')
        visits.append((int(overlap[0]),cut['id']))
        penalty.append(cut['id'])
        implicated.extend(cut['local'])
    visits.sort()
    trace={}
    for pos,key in visits:
        trace.setdefault(key,pos)
    return dict(routeId=rid,addresses=len(ids),trace=digest(ids),km=route['km'],steps=ends['through'],
                coastalNodeIds=ends['locations'],ports=ends['ports'],ends=[int(body[0]),int(body[-1])],
                firstVisit=trace,bands=sorted(set('band_'+str(k) for k in mesh['climate'][at])),
                landings=landing,passages=sorted(set(implicated)),chokes=sorted(penalty))


def bind(net,dates,src,paths,ends,bank,motion,mesh,local):
    by_id={e['id']:e for e in src['physical']}
    nodes={}
    for port in src['ports']:
        a,b=port['cell']
        for k,v in [(port['hub'],port['core']),(port['water'],b),(port['id'],a)]:
            require(nodes.setdefault(k,v)==v,'node address')
    active=cuts(net,mesh,local,paths)
    for name,e in by_id.items():
        obs=dates['edges'][name]
        require(digest(paths[name])==obs['source']==net['weather'][name]['trace'],'path address')
        if e['kind']=='sea':
            index=np.unique(parent(paths[name]))
            time=np.logical_and.reduce(motion[index],axis=0)
            require(obs['dates']['intervals']==windows(time)['intervals'],'temporal intersection')
    output=[]
    h=src['sea']
    require(len(by_id)==len(src['physical']) and len(ends)==len(net['owner']['candidateRoutes']),'line count')
    for route,dest in zip(net['owner']['candidateRoutes'],ends,strict=True):
        require(route['routeId']==dest['route'],'destination')
        ids=candidate_path(nodes,by_id,paths,route)
        end={**dest,'pairs':bank['pairs'][dest['ports']]}
        entry=line(ids,h,mesh,local,active,route,end)
        output.append(entry)
    return dict(rows=output,cuts=active,matched=sum(e['kind']=='sea' for e in by_id.values()))


def coverage(group,region,landing,by_member):
    identifier=group['id']
    members=group['members']
    hits=[]
    for trial in region.values():
        hits.extend(r['routeId'] for r in trial['rows'] if identifier in r['landings']+r['passages'])
    known=[t for k in members for t in by_member[group['sea'],k]]
    ids=sorted(t['coastalNodeId'] for t in known)
    require(ids and all(landing[u]['local']==identifier for u in ids),'coast')
    return dict(id=identifier,members=members,landings=ids,
                routes=sorted(set(hits)),candidates=len(hits))


def inspect(q,out,s):
    from roots import CONFIRMED
    motion=read(out/f'{s}-motion.json')
    arrays=unpack(out/f'{s}-motion.npz')
    require(fingerprint(motion)==row('motion',s)['receipt'] and content(arrays)==motion['fields'],'access')
    archive,mesh=read_geometry(q,s)
    require(np.array_equal(mesh['sea'],arrays['sea']) and archive['coordinates']==motion['address'],'water cells')
    wet=np.unpackbits(arrays['window'],axis=1,bitorder='little').astype(bool).T.copy()
    folder=q/'network'/'cosine-1'
    sailing=q/'sailing'/'cosine-1'
    index=read(folder/f'{s}-summary.json')
    clock=read(sailing/f'{s}.json')
    cert=CONFIRMED[s]
    bank=unpack(folder/f'{s}-ports.npz')
    require(fingerprint(index)==cert['survey'] and fingerprint(clock)==cert['times'],'network')
    coast,reach,groups,ends=[read(out/f'{s}-{tag}.json') for tag in ('contacts','access','local','destinations')]
    for (a,file,field) in [(coast,'shore','records'),(reach,'approach','record'),
                           (groups,'locality','result'),(ends,'destinations','record')]:
        require(a['origin']==cert['origin']==motion['physical'] and fingerprint(a)==row(file,s)[field],file)
    items=groups['groups']
    by_member={}
    for r in coast['coastContacts']:
        key=(int(r['seaRegionId'][4:]),r['area'])
        by_member.setdefault(key,[]).append(r)
    landing={z['coastalNodeId']:z for z in reach['coasts']}
    local=grouped(items)
    region={}
    for label in ('linked','expanded'):
        net=read(folder/f'{s}-{label}.json')
        paths=unpack(folder/f'{s}-{label}.npz')
        dates=read(sailing/f'{s}-{label}.json')
        require(fingerprint(net)==index[label]['evidence'] and fingerprint(dates)==clock[label]['evidence'],'alignment')
        region[label]=bind(net,dates,net['input'],paths,ends[label],bank,wet,mesh,local)
    links=[r for r in groups['links'] if r['common']]
    geometry=[]
    for group in items:
        entry=shape(group,links,SimpleNamespace(body=mesh['body']),mesh)
        entry.update(coverage(group,region,landing,by_member))
        geometry.append(entry)
    payload=dict(version='measured-corridor-incidence-1',seed=s,physical=cert['origin'],clock=cert['ledger'],
                 address=motion['address'],fields=motion['fields'],dt=motion['dt'],n=motion['steps'],
                 seas=motion['seas'],groups=geometry,ancestry=groups['ancestry'],samples=region)
    dest=out/f'{s}-incidence.json'
    emit(dest,payload)
    def summary(data):
        lines=data['rows']
        affected={k for r in lines for k in r['passages']}
        visits={k for r in lines for k in r['landings']}
        return dict(routes=len(lines),wet=data['matched'],boarding=len(visits),bank=len(affected),
                    additional=len(affected-visits),groups=len(visits|affected),cuts=len(data['cuts']),
                    crossings=sum(len(r['chokes']) for r in lines),closed=sum(not r['steps'] for r in lines),
                    coupled=sum(bool(c['local']) for c in data['cuts']))
    return dict(seed=s,origin=cert['origin'],sha=sha256(dest.read_bytes()).hexdigest(),
                groups=len(geometry),**{label:summary(data) for label,data in region.items()})


if __name__=='__main__':
    print(json.dumps([inspect(Path(sys.argv[1]),Path(sys.argv[2]),int(k)) for k in sys.argv[3:]],indent=1))
