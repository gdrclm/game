"""Reconcile local inventories and actual contacts before rasterization."""
from pathlib import Path
import sys
import json
from collections import Counter
import numpy as np
import shapely as sh
from source import b,catalog,initial,reservoir
from native import generate

db=catalog(Path(sys.argv[1]))
folder=Path(sys.argv[2])
grid=db['typ'].reshape(180,360)
neighbors=set()
for a,z in [(grid,np.roll(grid,1,1)),(grid[:-1],grid[1:])]:
    neighbors.update(tuple(sorted(t)) for t in zip(a.flat,z.flat))


def inspect(p,r,info):
    poly=np.array([v.polygon for v in p])
    area=sh.area(poly)
    stocks=reservoir(db,r)
    roles=np.array([role for _,role,_ in r])
    # Normalize only for testing coincident boundaries on rotated parcels.
    # Projection and inventory always use the original polygons.
    tab={}
    for i,(piece,(k,role,path)) in enumerate(zip(p,r,strict=True)):
        if role=='core':
            tab[piece.source+'/'+str(k)]=[i]
        elif path:
            tab[path].append(i)
    claimed=set()
    minContact=np.inf
    for route in info['paths']:
        key,ids=(route['key'],route['profiles']) if isinstance(route,dict) else route
        a=tab[key]
        assert [r[i][0] for i in a]==ids
        for k in ids:
            ref=key.rsplit('/',1)[0],k
            assert ref not in claimed
            claimed.add(ref)
        for i,j in zip(a,a[1:]):
            assert abs(area[j]-db['area'][r[j][0]])<1e-9
            contact=poly[j].boundary.intersection(poly[i].buffer(1e-9)).length
            assert contact>1e-7
            minContact=min(minContact,contact)
    types=db['typ'][[i for i,_,_ in r]]
    i,j=sh.STRtree(poly).query(poly)
    mask=(roles[i]=='core') & np.isin(roles[j],['background','end'])
    ii,jj=i[mask],j[mask]
    # One-sided intersection with a thin band also covers split A1 faces.
    # Drop isolated point contacts and sub-tolerance traces.
    edges=sh.length(sh.intersection(sh.boundary(poly[ii]),sh.buffer(poly[jj],1e-9)))
    valid=edges>1e-6
    pairs=Counter(types[q] for q in ii[valid])
    unknown=[v for v in pairs if tuple(sorted((v,'A1'))) not in neighbors]
    totals={}
    for role in sorted(set(roles)):
        sel=roles==role
        totals[str(role)]=dict(area=float(area[sel].sum()),paired=(area[sel]@stocks[sel]).tolist(),
              sedimentFree=float(area[sel & (stocks[:,1:6:2].sum(1)==0)].sum()))
    assert np.isclose(sum(v['area'] for v in totals.values()),b.FRAME.area,atol=1e-8,rtol=0)
    return dict(inventory=totals,claims=len(claimed),minContact=minContact if claimed else None,direct=pairs,
                noTypeAnalogue=unknown,directLength=float(edges[valid].sum()))


out={}
for kind in ['matched','native']:
    dest=folder if kind=='matched' else folder/kind
    rows=json.loads((dest/'results.json').read_text())['rows']
    out[kind]=[]
    for row in rows:
        key=int(row['origins'][0]['key'].split('/')[1],16)
        p,r,info=(initial if kind=='matched' else generate)(key,db)
        assert info['hash']==row['hash']
        z=inspect(p,r,info)
        if kind=='matched':
            z['bare']=inspect(*initial(key,db,transitions=False))
        print(kind,row['seed'],z['direct'],z['noTypeAnalogue'],flush=True)
        out[kind].append(dict(seed=row['seed'],**z))
(folder/'stocks.json').write_text(json.dumps(out,indent=1,allow_nan=False)+'\n')
