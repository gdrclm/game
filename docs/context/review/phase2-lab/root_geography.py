"""Post-formation measurement of a sphere. Neither the surface nor the route search reads this module."""
import numpy as np
from geography import continents,LIMIT
from tiles import components,attest,N
from ground import read_solid,subset
from simulation import inputs
from root_source import seed32
from proof4 import fingerprint,read
from hashlib import sha256


def connected(p,z,q):
    if (z.shape!=(N,) or q.shape!=(N,) or not np.isfinite(z).all() or
        not np.isfinite(q).all() or not ((q>=0)&(q<=1)).all()):
        raise ValueError('unsupported continental source')
    a,_,_=continents(z,q,p.i,p.j)
    mask=z>0
    body=components(mask,p.i,p.j)
    size=np.bincount(body[mask],minlength=N)
    patches=components(mask&(q>.5),p.i,p.j)
    rows=[]
    for i in np.flatnonzero(size>=LIMIT):
        ids=patches[body==i]
        area=np.bincount(ids[ids>=0])
        rows.append(dict(anchorCell=int(i),landCells=int(size[i]),continentalCells=int(area.sum()),
            largestContinentalPatchCells=int(area.max(initial=0))))
    assert rows==a
    return rows,body,size


def material(p,out,rock):
    seed=seed32(rock['seed'])
    m,x=read_solid(out,seed)
    kin=read(out/f'{seed}-kinship.json')
    layer=(out/f'{seed}-ground.json').read_bytes()
    if not (fingerprint(m)==rock['origin'] and m['physical']==rock['physical']
            and m['streams']==inputs(seed)['streams'] and m['W']==inputs(seed)['W']
            and fingerprint(kin)==rock['kinship'] and sha256(layer).hexdigest()==rock['sha']):
        raise ValueError('geography source mismatch')
    rebuilt=subset(p,m,x,kin)
    if rebuilt!=read(out/f'{seed}-ground.json'):
        raise ValueError('geography evidence changed')
    rows,body,size=connected(p,x['z'],x['q'])
    support=sum(2*r['largestContinentalPatchCells']>=r['landCells'] for r in rows)
    assert [r|{'supported':2*r['largestContinentalPatchCells']>=r['landCells']} for r in rows]==kin['continents']
    islands=np.flatnonzero((size>0)&(size<LIMIT)).tolist()
    assert [r['anchor'] for r in kin['islands']]==islands
    mountains=[r['id'] for r in kin['mountains']]
    assert len(set(mountains))==len(mountains)
    for k,v in dict(continents=len(rows),supported=support,islands=len(islands),mountains=len(mountains)).items():
        assert rock['measured'][k]==v,k
    return dict(seed=seed,macroSeed=m['streams']['macroGeographySeed'],stone=rock['origin'],
        kinship=rock['kinship'],height=m['geology']['z'],minimumLandCells=LIMIT,continents=rows,
        supportedBodyCount=support,mountains=mountains,detached=islands),body,size


def limits(row):
    # Only tested upstream predicates can be reported before a coastline survey.
    cases=[('continent_count',len(row['continents']),2,['finalRelativeElevationField']),
        ('mountain_system',len(row['mountains']),1,['mountainSystems'])]
    if row['supportedBodyCount']<len(row['continents']):
        cases.insert(1,('connected_continental_support',row['supportedBodyCount'],2,
                       ['finalRelativeElevationField','continentalCrust.sources']))
    return [dict(code=k,actual=a,required=n,sources=fields) for k,a,n,fields in cases if a<n]


def shoreline(s,observed):
    frame,body,size=observed
    t=s.t
    if not (frame['seed']==s.s and frame['stone']==s.meta['stone'] and np.array_equal(body,t.body)
            and np.array_equal(t.z>0,~t.liquid[t.parent])):
        raise ValueError('unverified coastline')
    # The mixed graph already proved a connected, sign-preserving refinement per parent.
    # Prove a true interior and a square on a refined parent of each detached body.
    attest(s.p,t,t.water,t.bank,t.wet)
    pairs=t.portToken
    assert np.array_equal(pairs,s.bearing['pairs'])
    index={}
    for j,k in enumerate(t.area):
        if size[k]<LIMIT:
            index.setdefault((int(k),int(t.oceanId[j])),[]).append(j)
    seals=[]
    for k in frame['detached']:
        candidates=np.flatnonzero((body==k)&(t.tokens[t.start]>=0))
        if not len(candidates):
            raise ValueError('unrefined island')
        at=t.start[candidates[0]]
        tile=t.tokens[at:at+64]
        assert np.array_equal(tile,64*candidates[0]+np.arange(64))
        dry=(t.z[at:at+64]>0).reshape(8,8)
        square=bool(np.any(dry[:-1,:-1]&dry[1:,:-1]&dry[:-1,1:]&dry[1:,1:]))
        interior=bool(np.any(dry[1:-1,1:-1]&dry[:-2,1:-1]&dry[2:,1:-1]&dry[1:-1,:-2]&dry[1:-1,2:]))
        assert dry.all() and square and interior
        shores=[]
        for (area,sea),indices in sorted(index.items()):
            if k!=area:
                continue
            j=min(indices,key=lambda z:(t.shoreSlope[z],z))
            a,b=map(int,pairs[j])
            assert t.body[a//64]==k and t.sea[b//64]==sea
            shores.append(dict(sea=sea,index=j,landCell=a,waterCell=b,edges=len(indices)))
        seals.append(dict(anchor=k,islandId='island_'+str(k),areaCells=int(size[k])*64,
                         square=square,interior=interior,witness=int(tile[0]),contacts=shores))
    emerged=[a for a in seals if a['contacts']]
    extent=dict(envelopeArea=int(N),clipped=0,detached=len(seals),emergent=len(emerged),
        dryArea=int((body>=0).sum()),openWaterArea=int(t.liquid.sum()),
        detachedArea=sum(a['areaCells'] for a in seals)//64,
        marineIslandArea=sum(a['areaCells'] for a in emerged)//64)
    assert extent['dryArea']+extent['openWaterArea']==N
    assert [a['anchor'] for a in seals]==frame['detached']
    return dict(**frame,extent=extent,bodies=seals,coast=s.meta['bank'],clock=s.meta['clock'])
