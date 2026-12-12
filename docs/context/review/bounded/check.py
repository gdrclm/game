"""Six controlled windows. No generation entry point or admission validator."""
from pathlib import Path
import json
import sys
import subprocess
import numpy as np
from scipy.ndimage import label
from source import b,S,F,ROOT,VERSION,initial,project,reservoir,catalog

SHAPES=dict(approved=(56,42,S),center=(16,12,S),wide=(64,48,1),coarse=(28,21,2*S),fine=(112,84,S/2))
OLD=json.loads((F/'results.json').read_text())['rows']


def reject(fn):
    try:
        fn()
    except (ValueError,TypeError):
        return
    raise AssertionError('Invalid input accepted')


def validate(parts,records,info,db):
    if len(parts)!=len(records) or len({o['key'] for o in info['origins']})!=len(info['origins']):
        raise ValueError('Broken lineage')
    unique=set()
    for path in info['paths']:
        key=path['key'].rsplit('/',1)[0]
        if not any(o['key']==key for o in info['origins']):
            raise ValueError('Unknown owner')
        for idx in path['profiles']:
            if (key,idx) in unique:
                raise ValueError('Duplicate parcel')
            unique.add((key,idx))
    for p,(i,role,trace) in zip(parts,records,strict=True):
        if not 0<=i<len(db['typ']) or p.profiles!=((int(db['group'][i]),1.),):
            raise ValueError('Broken profile')
        if role in ('end','margin'):
            if not trace or (trace.rsplit('/',1)[0],i) not in unique:
                raise ValueError('Missing transect')
        if (role in ('end','background'))!=(db['typ'][i]=='A1'):
            raise ValueError('Invalid role')
    b.validate(parts,b.FRAME)


def metrics(g,layers,x,f,err):
    flags=f[:,0]+f[:,1]>f[:,2]
    grid=flags.reshape(-1,g['width'])
    positive=np.flatnonzero(g['cover'].sum(0)>0)
    counts=[label((g['origin']==i).reshape(grid.shape))[1] for i in positive]
    return dict(area=(f.sum(0)*g['step']**2).tolist(),projection=err,errors=g['errors'],
                fragments=sum(n>1 for n in counts),hidden=counts.count(0),
                edges=sum(int(np.count_nonzero(np.diff(grid,axis=a))) for a in [0,1]),
                rmsT=float(x[:,0].std()),meanT=float(x[:,0].mean()),meanMass=float(x[:,1].mean()),
                meanRho=float(np.mean(x[:,1]/x[:,0])),zeroSed=int((layers[:,1:6:2].sum(1)==0).sum()),
                layerHash=b.digest(layers.tolist()),weights=b.digest(g['witnesses']))


def trial(row,rev,hist,db,out):
    seed=row['seed']
    assert seed==hist['seed']==rev['seed'] and row['key']==rev['key']==hist['key']
    assert row['inventory']==rev['inventory']==hist['inventory']
    assert [row['velocity'],rev['velocity']]==hist['motion'] and row['edges']!=rev['edges']
    key=row['key']
    p,r,info=initial(key,db)
    validate(p,r,info,db)
    assert sorted((z['key'],z['sample']) for z in hist['origins'])==sorted((z['key'],z['sample']) for z in info['origins'])
    original=reservoir(db,r)
    assert all(o['holes']==o['observedHoles'] for o in info['origins'])
    assert len({o['key'] for o in info['origins']})==len(info['origins'])
    corrupt=db['pair'].copy()
    corrupt[r[0][0],0,1]=-1
    bad=dict(db,pair=corrupt)
    tests=[lambda:reservoir(bad,r),lambda:initial(key,db,admission=True),
           lambda:initial(key,db,W=.1),lambda:initial(key,db,route=0),
           lambda:initial(key,db,stretch=True),lambda:initial(key,db,sedimentTransfer=True),
           lambda:initial(key,db,magma=True),lambda:initial(key,db,drop='unknown'),
           lambda:validate(p,r,dict(info,paths=info['paths']*2),db),
           lambda:validate(p,r[1:],info,db),lambda:b.validate(p+p[:1],b.FRAME),
           lambda:b.validate(p[1:],b.FRAME),lambda:project(p,r,db,(1,1,0))]
    for fn in tests:
        reject(fn)
    arrays={}
    stats={}
    checks={}
    def measure(name,items,shape):
        parts,records=items
        g,ls,x,f,err=project(parts,records,db,shape)
        stats[name]=metrics(g,ls,x,f,err)
        arrays[name]=np.c_[x[:,0],x[:,1]/x[:,0]].tolist()
        return g,ls,x,f
    for name,shape in SHAPES.items():
        g,ls,x,f=measure(name,(p,r),shape)
        if name in ('approved','coarse','fine'):
            k=shape[0]//28
            checks[name]=np.column_stack([ls,f,g['cover']]).reshape(21,k,28,k,-1).mean((1,3))
        if name=='approved':
            state=dict(seed=seed,macroSeed=row['macroSeed'],inventory=row['inventory'],columns=arrays[name],
                       fractions=f.tolist(),width=shape[0],height=shape[1])
            (out/f'{seed}-input.json').write_text(json.dumps(state))
    resolution=max(float(abs(v-checks['coarse']).max()) for v in checks.values())
    assert resolution<1e-8
    q,s,_=initial(key,db,transitions=False)
    measure('cores',(q,s),SHAPES['approved'])
    assert arrays['cores']!=arrays['approved']
    # Compare raw stocks to grouping on exactly the same geometry and pool.
    y=b.project(q,*SHAPES['approved'])
    arrays['grouped']=np.c_[y['T'],y['rho']].tolist()
    drop=max(info['origins'],key=lambda t:t['visible'])['key']
    q,s,d=initial(key,db,drop=drop)
    assert all(a.source!=drop for a in q) and all(not z['key'].startswith(drop+'/') for z in d['paths'])
    measure('removed',(q,s),SHAPES['approved'])
    assert arrays['removed']!=arrays['approved']
    q,s,d=initial(rev['key'],db,reverse=True)
    assert d==info and r==s and np.array_equal(reservoir(db,s),original)
    measure('restore',(q,s),SHAPES['approved'])
    assert stats['restore']==stats['approved']
    # The catalog retains zeros even for the 39 previously lost local stocks.
    rawZero=[z['cell'] for z in hist['active'] if z['rawSed'][0]==0]
    assert all(not db['pair'][i,:3].any() for i in rawZero)
    (out/f'{seed}.json').write_text(json.dumps(arrays,allow_nan=False))
    (out/f'{seed}-provenance.json').write_text(json.dumps(
        [(a.source,a.polygon.wkb_hex,*v) for a,v in zip(p,r,strict=True)]))
    return dict(seed=seed,key=key,inventory=row['inventory'],removed=drop,invalid=len(tests),
                resolution=resolution,layerZeros=(original[:,::2]==0).sum(0).tolist(),
                emptySediment=int((original[:,1:6:2].sum(1)==0).sum()),priorZeros=len(rawZero),
                parts=len(r),states=stats,**info)


def main(archives,out,node):
    db=catalog(archives)
    out.mkdir(exist_ok=True,parents=True)
    def bridge(mode):
        return json.loads(subprocess.check_output([node,b.ROOT/'bridge.cjs',mode,out]))
    rows=[]
    for a,z,h in zip(bridge('forward'),bridge('reverse'),OLD,strict=True):
        rows.append(trial(a,z,h,db,out))
        print(a['seed'],len(rows[-1]['paths']),flush=True)
    for r,water in zip(rows,bridge('water'),strict=True):
        assert r['seed']==water['seed']
        v=r['water']=water['output']
        assert v['approved']==v['restore'] and len({v[k]['field'] for k in ['cores','grouped','approved','removed']})==4
    (out/'results.json').write_text(json.dumps(dict(version=VERSION,shapes=SHAPES,rows=rows),indent=1,allow_nan=False)+'\n')


if __name__=='__main__':
    main(Path(sys.argv[1]),Path(sys.argv[2]),sys.argv[3])
