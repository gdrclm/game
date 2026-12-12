"""Isolated paired observations, exact clipping checks and interventions."""
import json
from pathlib import Path
import subprocess
import sys
import numpy as np
from scipy.ndimage import label
import shapely as sh
import bodies as b

OBS=b.OBS
ROOT=b.ROOT
T,M=b.T,b.M
ELIGIBLE=sorted({'A1'}|{row['code'] for row in OBS['donors']})
PAIRS={tuple(p) for p in OBS['pairIds']}
NS={tuple(sorted([i,k])) for i,s in enumerate(b.STATES) for k,_ in s['neighbors']}
GRIDS=dict(half=(16,12,.5),matched=(16,12,1),double=(16,12,2),
           coarse=(8,6,2),fine=(32,24,.5),wide=(64,48,1),
           sphereArea=(16,12,float(np.sqrt(OBS['areaKm2']/(256*128))/OBS['stepKm'])))


def components(v, width):
    return int(label(v.reshape(-1,width))[1])


def corr(x,y):
    if min(np.ptp(x),np.ptp(y))<1e-10:
        return None
    return float(np.corrcoef(x,y)[0,1])


def metrics(width,kind,profile,thick,rho):
    cells=np.arange(len(kind)).reshape(-1,width)
    out={}
    for axis,i,j in [('EW',cells[:,:-1],cells[:,1:]),('NS',cells[:-1],cells[1:])]:
        a,c=i.ravel(),j.ravel()
        pairs=[tuple(sorted((int(x),int(y)))) for x,y in zip(profile[a],profile[c])]
        observed=np.array([p in PAIRS for p in pairs])
        eligible=np.isin(b.CODES[profile],ELIGIBLE)
        both=eligible[a]&eligible[c]
        cross=(profile[a]//4!=profile[c]//4)
        ocean=(b.CODES[profile[a]]=='A1')^(b.CODES[profile[c]]=='A1')
        out[axis]=dict(eligible=int(both.sum()),eligibleMissing=int((both&~observed).sum()),
                       unseenTypeChange=int((cross&~observed).sum()),directOcean=int(ocean.sum()),
                       unseenOcean=int((ocean&~observed).sum()),edges=len(a),same=int((kind[a]==kind[c]).sum()),
                       unseenNS=sum(p not in NS for p in pairs),unseen=sum(p not in PAIRS for p in pairs),
                       corrT=corr(thick[a],thick[c]),corrRho=corr(rho[a],rho[c]),
                       meanJumpT=float(abs(thick[a]-thick[c]).mean()))
    out.update(components=sum(components(kind==k,width) for k in set(kind)),types=len(set(kind)),
               meanT=float(thick.mean()),meanRho=float(rho.mean()),pairCorrelation=corr(thick,rho),
               sdT=float(thick.std()),sdRho=float(rho.std()))
    return out


def describe(g):
    stats=metrics(g['width'],g['kind'],g['profile'],g['T'],g['rho'])
    support=np.flatnonzero(g['cover'].sum(0)>0)
    count=[components(g['origin']==i,g['width']) for i in support]
    stats.update(origins=len(support),
                 nonzero=[dict(key=g['keys'][i],area=float(g['cover'][:,i].sum()*g['step']**2),
                               fragments=n,peak=float(g['cover'][:,i].max())) for i,n in zip(support,count)],mixed=int(((g['cover']>0).sum(1)>1).sum()),
                 hidden=count.count(0),split=sum(k>1 for k in count),errors=g['errors'],
                 bodyArea=float(g['cover'][:,[not k.endswith('/A1') for k in g['keys']]].sum()*g['step']**2),
                 hash=b.digest(g['witnesses']))
    return stats


def source_ledger(bodies,wide):
    union=sh.Polygon()
    rows=[]
    for body in sorted(bodies,key=lambda x:(x.priority,x.key),reverse=True):
        raw=body.geometry
        clipped=raw.intersection(b.FRAME)
        visible=clipped.difference(union)
        union=union.union(clipped)
        i=wide['keys'].index(body.key) if body.key in wide['keys'] else None
        a=wide['cover'][:,i].sum() if i is not None else 0
        assert abs(a-visible.area)<1e-9
        rows.append(dict(key=body.key,sample=body.sample,priority=str(body.priority),
                         area=raw.area,compact=4*np.pi*raw.area/raw.length**2,
                         clipped=clipped.area,visible=visible.area,
                         parts=sum(p.area>0 for p in sh.get_parts(visible)),
                         raster=components(wide['origin']==i,wide['width']) if i is not None else 0))
    # All internal boundaries with the substrate are exposed before
    # discretization. Do not count the crop boundary as a material change.
    assert abs(union.area-sum(r['visible'] for r in rows))<1e-8
    return rows,union.boundary.difference(b.FRAME.boundary).length


def fixtures():
    def reject(fn):
        try:
            fn()
        except (ValueError,TypeError):
            return
        raise AssertionError('Expected rejection')
    def part(key,poly,profile=4):
        return b.Piece(key,poly,((profile,1.),))
    # Equal areas of two different materials: mass-weighted density and a stable tie.
    a=part('a',sh.box(-.5,-.5,0,.5))
    c=part('c',sh.box(0,-.5,.5,.5),16)
    cell=sh.box(-.5,-.5,.5,.5)
    b.validate([a,c],cell)
    mix=b.project([c,a],1,1,1)
    assert mix['origin'][0]==0 and mix['keys'][0]=='a'
    assert mix['T'][0]==(T[4]+T[16])/2 and mix['mass'][0]==(M[4]+M[16])/2
    wrong=float((M[4]/T[4]+M[16]/T[16])/2)
    assert abs(mix['rho'][0]-wrong)>1e-4
    # A thin neck is a valid continuous connection even if it loses the cell vote.
    shape=sh.union_all([sh.box(-2,-1,-1,1),sh.box(1,-1,2,1),sh.box(-1,-.1,1,.1)])
    body=part('test',shape,16)
    pieces=[body,part('back',b.FRAME.difference(shape))]
    b.validate(pieces,b.FRAME)
    g=b.project(pieces,4,2,1)
    assert shape.geom_type=='Polygon' and components(g['origin']==1,4)==2
    assert abs(g['cover'][:,1].sum()-shape.area)<1e-12
    # Identical donor and adjacent bodies still have distinct provenance.
    for d in OBS['donors']:
        assert d['skipped']==0
        b.marked_body('fixture',0,d,(0.,0.),0.)
    donor=OBS['donors'][0]
    x=b.marked_body('A',1,donor,(0.,0.),0.)
    y=b.marked_body('B',1,donor,(0.,0.),0.)
    equal=b.owned([x,y],[part('o',b.FRAME)])
    assert {p.source for p in equal}=={'B','o'}
    assert b.fingerprint(equal)==b.fingerprint(b.owned([y,x],[part('o',b.FRAME)]))
    for fn in [lambda:b.validate([a],cell),lambda:b.validate([a,c,c],cell),
               lambda:b.validate([b.Piece('x',cell,((4,.8),))],cell),
               lambda:b.validate([b.Piece('x',cell,((4,np.nan),))],cell),
               lambda:b.owned([x,x],[]),lambda:b.project([a,c],1,1,0),
               lambda:b.make_sources(-1),lambda:b.make_sources(0,route=1),
               lambda:b.make_sources(0,admission=True),lambda:b.make_sources(0,q=.2)]:
        reject(fn)
    # Verify an edge-clipped body and preserve separate IDs for touching
    # bodies of identical profile. A full-area ownership tie is deterministic.
    halves=[part('A',sh.box(-1,-.5,0,.5)),part('B',sh.box(0,-.5,1,.5))]
    same=b.project(halves,2,1,1)
    assert len(set(same['origin']))==2 and len(set(same['kind']))==1
    assert b.project(halves,1,1,1)['cover'].tolist()==[[.5,.5]]
    return dict(correctDensity=float(mix['rho'][0]),wrongDensity=wrong,neckArea=shape.area,
                neckFragments=2,tieWinner='B',rejected=10,connectedDonors=len(OBS['donors']))


def run(row,rev,folder):
    seed=row['seed']
    assert row['velocity']!=rev['velocity'] and row['edges']!=rev['edges']
    assert row['inventory']==rev['inventory'] and row['key']==rev['key']
    src,base=b.make_sources(row['key'])
    pieces=b.owned(src,base)
    other,foundation=b.make_sources(rev['key'])
    check=b.owned(other[::-1],foundation[::-1])
    assert b.fingerprint(pieces)==b.fingerprint(check)
    grids={k:b.project(pieces,*shape) for k,shape in GRIDS.items()}
    center=grids['matched']
    assert b.project(check,*GRIDS['matched'])['witnesses']==center['witnesses']
    wide=grids['wide']
    sources,interface=source_ledger(src,wide)
    assert interface>0
    # Registration of the same physical aperture across all resolutions.
    for field in ['cover','fractions','T','mass']:
        parent=grids['coarse'][field].reshape(6,8,-1)
        for k,r in [('fine',4),('matched',2)]:
            v=grids[k][field].reshape(6,r,8,r,-1).mean((1,3))
            assert np.max(abs(parent-v))<1e-9
        crop=wide[field].reshape(48,64,-1)[18:30,24:40]
        assert np.max(abs(crop-center[field].reshape(12,16,-1)))<1e-10
    target=max(sources,key=lambda p:p['visible'])['key']
    subset=[s for s in src if s.key!=target]
    removed=b.project(b.owned(subset,base),*GRIDS['wide'])
    touched=wide['cover'][:,wide['keys'].index(target)]>0
    assert target not in removed['keys'] and touched.any() and (~touched).any()
    assert np.max(abs(removed['T'][~touched]-wide['T'][~touched]))<1e-9
    assert np.max(abs(removed['mass'][~touched]-wide['mass'][~touched]))<1e-9
    changed=np.abs(removed['T']-wide['T'])>1e-9
    assert changed.any() and not changed[~touched].any()
    restored=b.owned(subset+[next(s for s in src if s.key==target)],base)
    assert b.fingerprint(restored)==b.fingerprint(pieces)
    old=np.array(row['grid']['profiles'])
    greedy=metrics(16,old//4,old,T[old],M[old]/T[old])
    prior=next(x for x in HISTORY if x['seed']==seed)
    assert greedy['EW']['unseenNS']+greedy['NS']['unseenNS']==prior['stats']['unseenPairs']
    assert greedy['components']==prior['stats']['families']
    # Preserve the joint rather than just the marginal shares for every cell.
    provenance=dict(keys=[dict(key=p.source,profiles=p.profiles) for p in pieces],
                    samples={k:g['witnesses'] for k,g in grids.items()})
    (folder/f'{seed}-shares.json').write_text(json.dumps(provenance,separators=(',',':')))
    columns={name:np.column_stack([g['T'],g['rho']]).tolist() for name,g in grids.items()}
    columns['removed']=np.column_stack([removed['T'],removed['rho']]).tolist()
    (folder/f'{seed}.json').write_text(json.dumps(columns))
    return dict(seed=seed,key=row['key'],macroSeed=row['macroSeed'],inventory=row['inventory'],
                velocities=[row['velocity'],rev['velocity']],sourceHash=b.fingerprint(pieces),
                changedSource=target,coveredCells=int(touched.sum()),changedCells=int(changed.sum()),restored=True,
                samples=sources,substrateContactL=interface,greedy=greedy,grids={k:describe(g) for k,g in grids.items()})


HISTORY=json.loads((ROOT.parent/'earth/results.json').read_text())['rows']
if __name__=='__main__':
    folder=Path(sys.argv[1])
    folder.mkdir(exist_ok=True,parents=True)
    def bridge(mode):
        return json.loads(subprocess.check_output([sys.argv[2],ROOT/'bridge.cjs',mode,folder]))
    tests=fixtures()
    forward,reverse=bridge('forward'),bridge('reverse')
    (folder/'forward.json').write_text(json.dumps(forward))
    rows=[run(row,rev,folder) for row,rev in zip(forward,reverse,strict=True)]
    for row,water in zip(rows,bridge('water'),strict=True):
        assert row['seed']==water['seed']
        row['water']=water['output']
        assert row['water']['wide']['field']!=row['water']['removed']['field']
    print(json.dumps(dict(version=b.VERSION,grids=GRIDS,fixtures=tests,rows=rows),indent=1,allow_nan=False))
