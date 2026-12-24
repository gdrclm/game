"""Independent geometric remeasurement and many-to-many identity/port handoff."""
from pathlib import Path
import sys
import json
import numpy as np
from join5 import ALL
from shore_source import measured,unpack,fingerprint,read,digest
from shores import grids,clusters,connections,overlaps,compare
from sphere import Planet,arc


def verify(t,rows,main):
    keys=connections(rows)
    if len(keys)!=len(rows):
        raise ValueError('duplicate shoreline choice')
    for row in rows:
        path=t.address(row['path'])
        sea,u,v=row['sea'],row['a'],row['b']
        if not (len(path)>=3 and u!=v and u not in main and t.body[t.parent[path[0]]]==u
                and t.body[t.parent[path[-1]]]==v and np.all(t.sea[t.parent[path[1:-1]]]==sea)):
            raise ValueError('land or basin mismatch')
        if len(np.unique(path))!=len(path):
            raise ValueError('cyclic path')
        w=path[1:-1]
        if len(w)>1 and not np.all(t.seaNet[w[:-1],w[1:]].A1>0):
            raise ValueError('non-edge')
        xyz=t.xyz[path]
        km=arc(xyz[:-1],xyz[1:])/1000
        km[[0,-1]]*=.5
        if not np.isclose(km.sum(),row['km'],rtol=1.e-12,atol=1.e-12):
            raise ValueError('shore length')
    # Both coast crossings must have been actual neighbouring faces.
    coast=(t.z[t.i]>0)!=(t.z[t.j]>0)
    edges=set((t.i[coast].astype(np.int64)*len(t.tokens)+t.j[coast]).tolist())
    for r in rows:
        a,b,c,d=t.address([r['path'][j] for j in (0,1,-2,-1)]).tolist()
        if any(min(u,v)*len(t.tokens)+max(u,v) not in edges for u,v in ((a,b),(c,d))):
            raise ValueError('noncoastal landing')


def ports(t,arr,bank,groups,main):
    # All measured contacts stay addressable through 'rows', including closed landings.
    table={}
    for g in groups:
        for i in g['members']:
            k=(g['sea'],i)
            assert k not in table
            table[k]=g['id']
    lookup={}
    for i,(a,b,c) in enumerate(zip(t.oceanId,t.area,t.hinterland,strict=True)):
        lookup.setdefault((int(a),int(b),int(c)),[]).append(i)
    entries=[]
    for (sea,area,access),rows in sorted(lookup.items()):
        h=np.array(rows)
        x,y=t.parent[t.bank[h]],t.parent[t.water[h]]
        assert (arr['body'][x]==area).all() and (arr['sea'][y]==sea).all() and (t.access[x]==access).all()
        pair=bank['pairs'][h]
        opens=bank['wet'][:,h]
        slope=bank['slope'][h]
        best=int(np.argmin(slope))
        assert np.isfinite(slope).all() and (slope>=0.).all()
        entries.append(dict(coastalNodeId=f'coast_{sea}_{area}_{access}',area=area,
            continentId='body_'+str(area) if area in main else None,
            islandId='island_'+str(area) if area not in main else None,
            seaRegionId='sea_'+str(sea),islandGroupId=table.get((sea,area)),
            sourceAccess=access,rows=rows,ports=len(h),openAtEnd=opens.sum(1).tolist(),
            alwaysAtEnd=int(opens.all(0).sum()),everAtEnd=int(opens.any(0).sum()),
            reliefRegionIds=['relief_'+str(i) for i in np.unique(arr['rock'][x])],
            leastSlope=dict(index=rows[best],tokens=pair[best].tolist(),value=float(slope[best]),
                land=int(x[best]),water=int(y[best]),km=float(t.coastDistance[h[best]])),
            trace=digest(pair,opens,slope,t.coastDistance[h])))
    return entries


def verify_ports(entries,bank):
    ids=set()
    indexes=[]
    for item in entries:
        k=item['coastalNodeId']
        if k in ids:
            raise ValueError('duplicate opportunity')
        ids.add(k)
        ix=item['rows']
        if len(ix)!=item['ports'] or any(i<0 or i>=len(bank['pairs']) for i in ix):
            raise ValueError('contact count')
        ix=np.array(ix)
        indexes.extend(ix.tolist())
        water=bank['sea'][ix]
        if not ((bank['area'][ix]==item['area']).all() and (bank['access'][ix]==item['sourceAccess']).all()
                and np.all(water==water[0]) and item['seaRegionId']=='sea_'+str(water[0])):
            raise ValueError('foreign water or body')
        sign=digest(bank['pairs'][ix],bank['wet'][:,ix],bank['slope'][ix],bank['km'][ix])
        if sign!=item['trace']:
            raise ValueError('altered landing')
        h=item['leastSlope']
        if h['index']!=int(ix[np.argmin(bank['slope'][ix])]) or h['tokens']!=bank['pairs'][h['index']].tolist():
            raise ValueError('landing anchor')
    if sorted(indexes)!=list(range(len(bank['pairs']))):
        raise ValueError('port coverage')


def shape(cluster,rows,t,arr):
    members=cluster['members']
    h=cluster['sea']
    selected=np.isin(t.body,members)
    # A shore group does not inherit the entire ocean's temperature bands.
    vals,n=np.unique(arr['climate'][selected],return_counts=True)
    order=np.lexsort((vals,-n))
    refs=['band_'+str(i) for i in vals[order]]
    nearest=[r for r in rows if r['sea']==h and r['a'] in members and r['b'] in members]
    pairs={tuple(sorted((r['a'],r['b']))) for r in nearest}
    degree=[sum(b in pair for pair in pairs) for b in members]
    assert all(degree)
    form='pair' if len(members)==2 else 'branched' if max(degree)>2 else 'chain' if 1 in degree else 'ring'
    return dict(archipelagoId=cluster['id'],islandIds=['island_'+str(i) for i in members],
        seaRegionIds=['sea_'+str(h)],primarySeaRegionId='sea_'+str(h),
        climateBandIds=refs,primaryClimateBandId=refs[0],cells=int(n.sum()),bandCells=n[order].tolist(),
        adjacency=form,links=len(pairs),longestNearestKm=max(r['km'] for r in nearest))


def inspect(p,q,out,s):
    t,bank,b,i,m=measured(p,q,s)
    data=read(out/f'{s}-shore.json')
    if data['seed']!=s or data['origin']!=i:
        raise ValueError('source')
    path=q/'projection'/m['mode']/str(s)
    arr=unpack(str(path)+'-addresses.npz')
    root=read(Path(str(path)+'-result.json'))['groups']
    main={a['anchorCell'] for a in b['continents']}
    ids={a['anchor'] for a in b['islands']}
    assert not (ids&main) and ids|main==set(t.body[t.body>=0].tolist())
    rows,groups=data['rows'],data['groups']
    verify(t,rows,main)
    assert groups==clusters(rows[::-1],main)
    assert groups==clusters([{k:r[k] for k in ('sea','a','b')} for r in rows],main)
    intersections=overlaps(groups,b)
    assert data['intersections']==intersections
    assert all(not x['intersections'] for x in overlaps(groups,dict(A=[],B=[])))
    entries=ports(t,arr,bank,groups,main)
    verify_ports(entries,bank)
    records=[shape(g,rows,t,arr) for g in groups]
    seaIds={v['seaRegionId'] for v in root['seaRegions']}
    climate={v['climateBandId'] for v in root['climateBands']}
    relief={v['reliefRegionId'] for v in root['reliefRegions']}
    assert all(g['primarySeaRegionId'] in seaIds and set(g['climateBandIds'])<=climate for g in records)
    assert all(g['seaRegionId'] in seaIds and set(g['reliefRegionIds'])<=relief for g in entries)
    candidate=dict(seed=s,origin=i,archipelagoGeometry=records,coastContacts=entries,
        groupsByOrigin=intersections,shore=fingerprint(data))
    (out/f'{s}-contacts.json').write_text(json.dumps(candidate,allow_nan=False,separators=(',',':')))
    def fails(call):
        try:
            call()
        except ValueError:
            return
        raise AssertionError('invalid support')
    fails(lambda:verify(t,[dict(rows[0],km=rows[0]['km']+1)],main))
    fails(lambda:verify(t,[dict(rows[0],sea=-1)],main))
    fails(lambda:verify_ports(entries[1:],bank))
    fails(lambda:verify_ports(entries+entries[:1],bank))
    swapped=bank['pairs'].copy()
    swapped[0]=swapped[0,::-1]
    fails(lambda:verify_ports(entries,dict(bank,pairs=swapped)))
    families=[v for row in intersections for v in row['intersections']]
    ocean=[r for r in groups if r['sea']==t.ocean]
    oceanMembers={v for r in ocean for v in r['members']}
    used={v for r in groups for v in r['members']}
    counts=lambda u:len({g['id'] for g in u}&{g['id'] for g in groups})
    return dict(seed=s,physical=i,shore=fingerprint(data),records=fingerprint(candidate),bodies=len(ids),
        groups=len(groups),ocean=len(ocean),members=len(used),openMembers=len(oceanMembers),
        occurrences=sum(len(g['members']) for g in groups),single=len(ids-used),
        small=sum(t.sizes[i]<7 for i in ids).item() if ids else 0,
        overlapping=sum(bool(r['intersections']) for r in intersections),
        fullyContains=sum(v['contained'] for v in families),matchingLinks=len(families),
        mutual=counts(clusters(rows,main,mutual=True)),nearest=len(rows),
        macro=compare(rows,data['alt']),unchangedMacro=counts(clusters(data['alt'],main)),
        endpoint=compare(rows,data['full']),unchangedEndpoint=counts(clusters(data['full'],main)),
        coastGroups=len(entries),landings=len(t.portToken),inlandWater=int((t.oceanId!=t.ocean).sum()),
        available=int(bank['wet'].any(0).sum()),allFour=int(bank['wet'].all(0).sum()),
        flooded=t.flooded,negative=5)


if __name__=='__main__':
    q,out=map(Path,sys.argv[1:3])
    cases=tuple(map(int,sys.argv[3:])) or ALL
    p=Planet()
    result=[]
    for s in cases:
        row=inspect(p,q,out,s)
        result.append(row)
        print(s,row['groups'],row['coastGroups'],file=sys.stderr,flush=True)
    print(json.dumps(result,indent=1,allow_nan=False))
