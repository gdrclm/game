"""Atlas-2 geological evidence. Read Atlas-1 outputs only after building the new crust."""
import json
import sys
from pathlib import Path
from types import SimpleNamespace
import numpy as np

from geology import (HERE, RHO, BETA, REFERENCE, N, KM, DISTANCE, build, drivers,
                     origin, plates, transfer, solve, face_axes, digest)
from sphere import Planet


def read(path):
    return json.loads(path.read_bytes())


def synthetic(p):
    # Cut the sphere at x=0. All 512 inter-chart faces lie on this plane.
    sides = (p.xyz[:,0]<0).astype(int)
    contact = sides[p.i]!=sides[p.j]
    assert np.array_equal(contact,p.seam) and contact.sum()==512
    axes = face_axes(p)
    def trial(a,b):
        return transfer(p,axes,sides,np.array([a,b],float))
    rest = [0,0,0]
    east = [0,1,0]
    west = [0,-1,0]
    for a in (rest,east):
        m,s,g,h,_ = trial(a,a)
        assert not g.any() and not h.any() and np.max(abs(s))<1e-14
        assert np.allclose(m@np.ones(N),1,rtol=0,atol=1e-14)
    # Relative motion parallel to the join produces shear only.
    _,s,g,h,_ = trial(rest,[1,0,0])
    assert np.allclose(abs(h[contact]),1) and not g.any() and not s.any()
    _,s,g,h,_ = trial(rest,east)
    _,r,u,v,_ = trial(rest,west)
    assert np.array_equal(u,-g) and not h.any() and not v.any()
    assert np.max(abs(s+r))<1e-14 and not g[~contact].any()
    # Fixed positive buoyancy. North compression raises both columns;
    # south extension lowers both. Test the polar and equatorial joins.
    poles = [int(p.mid[:,2].argmax()),int(p.mid[:,2].argmin())]
    assert np.all(contact[poles]) and min(abs(p.mid[poles,2]))>.9999
    for face,sign in zip(poles,[1,-1]):
        cells = [p.i[face],p.j[face]]
        assert sign*g[face]<0 and np.all(sign*s[cells]>0) and np.all(sign*r[cells]<0)
        np.testing.assert_allclose(s[cells],-.5*g[face]*DISTANCE*p.length[face]/p.area,atol=1e-14)
    assert np.count_nonzero(g[contact]>0)==np.count_nonzero(g[contact]<0)==256
    assert np.max(abs(g[contact & (abs(p.mid[:,2])<.01)]))<.01
    try:
        transfer(p,axes,sides,np.array([rest,east]),step=1e6)
        raise AssertionError('unsafe step accepted')
    except ValueError as exc:
        assert 'CFL' in str(exc)
    for w in (-1,np.nan):
        try:
            solve(s,w)
            raise AssertionError('invalid water source accepted')
        except ValueError as exc:
            assert 'inventory' in str(exc)
    assert np.maximum(-solve(s,0)[0],0).sum()<1e-12
    return dict(polarFaces=poles,gap=g[poles].tolist(),strain=s[p.i[poles]].tolist(),
                opening=256,closing=256,maxReversalError=float(abs(s+r).max()),
                shearOnlyFaces=int(contact.sum()),failedClosed=['CFL','negativeW','nanW'])


def rotation(p,axes,owners,omega,motion):
    # Proper rotation by 90 degrees about x. Rotate the physical frame,
    # including the directions in which the legacy random draws are expressed.
    Q = np.array([[1,0,0],[0,0,-1],[0,1,0]])
    t = SimpleNamespace(**{name:getattr(p,name)@Q.T for name in ('xyz','east','south','mid','normal')},
                        i=p.i,j=p.j,length=p.length,area=p.area)
    new,w = plates(t,motion)
    assert np.array_equal(new,owners) and np.allclose(w,omega@Q.T)
    baseline = transfer(p,axes,owners,omega)
    rotated = transfer(t,axes@Q.T,new,w)
    error = [np.max(abs((rotated[0]-baseline[0]).data),initial=0)]
    error.extend(np.max(abs(a-b)) for a,b in zip(rotated[1:],baseline[1:]))
    assert max(error)<1e-13
    return float(max(error))


def ancestry(registry,state,matrix,original,core):
    """Expand actual transfers by half-column and owner, independently of aggregation."""
    slip = state['slip'].ravel()
    layer = state['layer']
    codes,roots = state['codes'],state['roots']
    profiles = registry['profiles']
    assert np.array_equal(layer,[profiles[str(k)][1] for k in range(N)])
    assert np.array_equal(codes,[profiles[str(k)][0] for k in range(N)])
    assert np.array_equal(slip,[p[1] for p in registry['pieces']])
    assert np.array_equal(original,layer[slip].reshape(N,2,12).mean(1))
    coo = matrix.tocoo()
    row,col,weight = coo.row,coo.col,coo.data
    slots = (col[:,None]*2+np.arange(2)).ravel()
    source = slip[slots]
    fraction = np.repeat(weight*.5,2)
    assert np.max(abs(np.bincount(slots,fraction,minlength=N*2)-.5))<1e-14
    before = np.zeros_like(layer)
    after = np.zeros_like(layer)
    np.add.at(before,roots,layer)
    np.add.at(after,roots[source],layer[source]*fraction[:,None])
    err = float((abs(before-after)/np.maximum(1,before)).max())
    assert err<1e-10
    # Reducing any one fragment must break its own audit even if neighbors mix.
    bad = fraction.copy()
    bad[bad.argmax()] *= .5
    assert np.max(abs(np.bincount(slots,bad,minlength=N*2)-.5))>.01
    projected = np.zeros_like(layer)
    np.add.at(projected,np.repeat(row,2),layer[source]*fraction[:,None])
    assert np.allclose(projected,matrix@original,rtol=1e-14,atol=1e-14)
    assert np.allclose(np.bincount(np.repeat(row,2),fraction*(codes[source]!='A1')),matrix@core)
    return dict(rootError=err,fragments=len(slots),roots=len(np.unique(roots)),
                routes=digest(np.stack([np.repeat(row,2),slots]).astype('<i4')),
                weights=digest(fraction.astype('<f8')),damagedRejected=True)


def jumps(p,mask,z,q,owners):
    a,b = p.i[mask],p.j[mask]
    km = abs(z[a]-z[b])*KM
    k = km.argmax()
    values = np.percentile(km,[50,95,99])
    return dict(faces=int(mask.sum()),plateChanges=int((owners[a]!=owners[b]).sum()),
                meanJumpKm=float(km.mean()),maxKm=float(km[k]),maxPair=[int(a[k]),int(b[k])],
                meanCrustContrast=float(abs(q[a]-q[b]).mean()),lengthKm=float(p.length[mask].sum()/1000),
                p50p95p99Km=values.tolist(),meanAbsoluteSlope=float((1000*km/p.distance[mask]).mean()))


def witness(p,field,maps,state,geo,matrix,raw,gap,shear,spans):
    pair = [81,174]
    face, = np.flatnonzero((p.i==81)&(p.j==174))
    assert p.seam[face]
    before = [field['owners'][j] for j in pair]
    assert abs(pair[0]-pair[1])>1 and all(j<256 for j in pair)
    assert not any(set(x['plateIds'])==set(before) for x in spans)
    adjacent = [field['owners'][j] for j in (173,174)]
    previous, = [x for x in spans if set(x['plateIds'])==set(adjacent)]
    assert previous['boundaryType']=='divergence' and adjacent[0]!=adjacent[1]
    near = dict(pair=[173,174],legacyPlates=adjacent,legacyType=previous['boundaryType'],
                legacySpan=previous['loadSpan'],
                currentPlates=[raw['motion'][geo['owners'].flat[k]]['plateId'] for k in (173,174)])
    assert geo['owners'].flat[81]==geo['owners'].flat[174] and gap[face]==shear[face]==0
    assert field['rise'][81]==field['rise'][174]==0
    cells = []
    for j in pair:
        x,y,z = p.xyz[j]
        item = matrix[j]
        donors = []
        for k,w in zip(item.indices,item.data):
            for slot in (2*int(k),2*int(k)+1):
                a = state['slip'].ravel()[slot]
                donors.append(dict(slot=slot,profile=int(a),parent=int(state['parent'][a]),
                                   root=int(state['roots'][a]),code=str(state['codes'][a]),fraction=float(w/2)))
        assert np.isclose(sum(row['fraction'] for row in donors),1,rtol=0,atol=1e-14)
        plate = raw['motion'][geo['owners'].flat[j]]
        cells.append(dict(cell=j,xyz=[x,y,z],latLonDeg=np.degrees([np.arcsin(z),np.arctan2(y,x)]).tolist(),
                          legacy=dict(owner=field['owners'][j],q=field['q'][j],freeBedKm=field['B'][j]*KM,
                                      supportKm=field['support'][j]*KM,loadedKm=maps['pre'][j]*KM,
                                      finalKm=maps['final'][j]*KM),
                          current=dict(owner=plate['plateId'],motionSeed=plate['seed'],q=float(geo['q'].flat[j]),
                                       bedKm=float(geo['bed'].flat[j]*KM),upliftKm=float(geo['uplift'].flat[j]*KM),
                                       loadedKm=float(geo['z'].flat[j]*KM),donors=donors)))
    return dict(face=int(face),distanceKm=float(p.distance[face]/1000),lengthKm=float(p.length[face]/1000),
                legacyLocalContact=False,legacyPairSpan=False,adjacent=near,gap=float(gap[face]),shear=float(shear[face]),
                jumpKm=float(abs(geo['z'].flat[81]-geo['z'].flat[174])*KM),cells=cells)


def inspect(p,d,i):
    from geology import KEYS
    geo = build(p,d,i)
    raw = drivers(i,False)
    trial = build(p,d,i,intervene=True)
    assert raw==drivers(i,True)
    drivers.cache_clear()
    restored = build(p,d,i)
    for check in [trial,restored]:
        assert geo['report']==check['report']
        for field in ('z','q','bed','uplift','owners'):
            assert np.array_equal(geo[field],check[field])
    report = geo['report']
    seed = report['seed']
    layers,core,proof = origin(d,i)
    owners,omega = plates(p,raw['motion'])
    axes = face_axes(p)
    matrix,strain,gap,shear,_ = transfer(p,axes,owners,omega)
    rotation_error = rotation(p,axes,owners,omega,raw['motion'])
    renamed = [dict(x,plateId=f'alias{k}') for k,x in enumerate(raw['motion'])]
    assert all(np.array_equal(a,b) for a,b in zip(plates(p,renamed),(owners,omega)))
    z,q = geo['z'].ravel(),geo['q'].ravel()
    free = (geo['bed']+geo['uplift']).ravel()
    W = report['W']
    physical = free-BETA*np.maximum(-z,0)-report['levelV']
    assert np.max(abs(z-physical))<1e-14 and np.all((q>=0)&(q<=1))
    assert solve(free,W*2)[1]>report['levelV']
    assert abs(np.sum(q*(1+strain))-core.sum())<1e-10
    contact = owners[p.i]!=owners[p.j]
    assert np.allclose(geo['uplift'].ravel()[strain>1e-12].clip(max=0),0)
    assert np.allclose(geo['uplift'].ravel()[strain<-1e-12].clip(min=0),0)
    assert (strain>1e-12).any() and (strain<-1e-12).any()
    # Counterfactual at fixed W, material, spherical mesh and sites.
    quiet,zero,_,_,_ = transfer(p,axes,owners,omega*0)
    assert not zero.any() and np.array_equal(quiet@layers,layers)
    assert proof['seed']==seed
    initial = ((layers[:,::2]-layers[:,1::2]/RHO).sum(axis=1)-REFERENCE)/KM
    z0,_ = solve(initial,W)
    reversed_map,reverse,_,_,_ = transfer(p,axes,owners,-omega)
    assert np.max(abs(strain+reverse))<1e-14
    back = reversed_map@layers
    zrev,_ = solve(((back[:,::2]-back[:,1::2]/RHO).sum(axis=1)-REFERENCE)/KM,W)
    assert np.any((z0>0)!=(z>0)) and np.any((zrev>0)!=(z>0))
    src = d/'causal-slip'
    field = read(src/f'{seed}-field.json')
    maps = read(src/'i'/f'{seed}-maps.json')
    assert np.max(abs(initial-maps['B']))<1e-12
    assert np.array_equal(core,maps['q']) and np.max(abs(z0-field['bed']))<1e-12
    assert read(src/f'{seed}-pre.json')['kinematics']==raw['digest']
    with np.load(d/f'{seed}-origin.npz') as data:
        state = dict(data)
    lineage = ancestry(read(src/f'{seed}-registry.json'),state,matrix,layers,core)
    old = read(HERE.parent/'planetary/evidence/comparison.json')[i]
    assert old['seed']==seed
    legacy = np.array(maps['final'])
    joined = (abs(p.i%256-p.j%256)+abs(p.i//256-p.j//256))>1
    assert joined.sum()==382
    measures = {}
    for key,mask in [('joined',joined),('old',~joined)]:
        control = jumps(p,mask,legacy,core,np.asarray(field['owners']))
        assert all(control[k]==v for k,v in old['inheritedEdges'][key].items())
        measures[key]=dict(atlas1=control,noMotion=jumps(p,mask,z0,core,owners),
                           atlas2=jumps(p,mask,z,q,owners))
    row = dict(report=report,phase0=KEYS[i]['causal']['map'],axisUnchanged=True,
               exactRestoration=True,rotationError=rotation_error,lineage=lineage,jumps=measures,
               absoluteShearMean=float(abs(shear[contact]).mean()),strainRange=[float(strain.min()),float(strain.max())],
               upliftRangeKm=[float(geo['uplift'].min()*KM),float(geo['uplift'].max()*KM)],
               changedLand=dict(atlas1=int(((legacy>0)!=(z>0)).sum()),quiet=int(((z0>0)!=(z>0)).sum()),
                                reversed=int(((zrev>0)!=(z>0)).sum())))
    if i==0:
        assert measures['joined']['atlas1']['maxPair']==[81,174]
        row['witness'] = witness(p,field,maps,state,geo,matrix,raw,gap,shear,read(src/f'{seed}-spans.json'))
    return row


if __name__=='__main__':
    p = Planet()
    print(json.dumps(dict(mesh=p.hash,stepM=DISTANCE,synthetic=synthetic(p),
                          worlds=[inspect(p,Path(sys.argv[1]),i) for i in range(4)]),
                     allow_nan=False,indent=1))
