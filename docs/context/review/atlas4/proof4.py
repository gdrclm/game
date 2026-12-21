"""Spherical source, causal transition and interval checks for Atlas-4 consumers."""
from hashlib import sha256
from pathlib import Path
import json
import sys
import numpy as np
from settings import HERE, VERSION, ROOTS, HOLDOUT
from pin import DAY, SHAPE, digest
from seeds import inputs
from simulation import (N, Planet, generate, refine, atmosphere, grid, Basins, KGM,
                        season_signature, clock_signature, yearly, signature, State, Clock, emit, save, publish)
from exchange4 import LV, FUSION, LS, HEAVY, GALE, STORM

PARTS=('.json','-terrain.npz','-weather.npz','-observations.npz')


def read(path):
    return json.loads(path.read_bytes(),parse_constant=lambda k: (_ for _ in ()).throw(ValueError(k)))


def unpack(path):
    with np.load(path,allow_pickle=False) as fields:
        if len(set(fields.files))!=len(fields.files):
            raise ValueError('duplicate arrays')
        return dict(fields)


def fingerprint(manifest):
    return sha256(json.dumps(manifest,sort_keys=True,allow_nan=False,separators=(',',':')).encode()).hexdigest()


def match(p,seed,a):
    src=inputs(seed)
    if a['version']!=VERSION or a['mode']!='joint' or a['seed']!=seed or type(a['seed'])!=int:
        raise ValueError('identity')
    if a['area']!=p.area or a['mesh']!=p.hash:
        raise ValueError('topology')
    if a['profile']!=src['profileHash'] or any(a[k]!=src[k] for k in ('streams','W')):
        raise ValueError('causal source')
    if not (a.get('heatAccumulator')=='Kahan' and a['snowExchange'] is True and a['levels']==[1,2,3,4]):
        raise ValueError('ablation')
    if len(a['seasons'])!=12 or len(a['years'])!=3:
        raise ValueError('time coverage')
    j=a['geology']
    if (j['seed']!=seed or j['W']!=a['W']['equivalentDepth'] or j['z']!=a['support']
            or j['mode']!='observed' or j['steps']!=1):
        raise ValueError('geological source')
    assert abs(j['waterErrorV'])<1e-12 and max(j['maxRootError'],abs(j['error']))<=1e-9
    return src


def events(a,o,bits):
    n=a['steps']
    if bits.shape!=(12*n,3*N//8) or clock_signature(bits)!=a['events']:
        raise ValueError('event clock')
    dt=90*24/n
    result={}
    for j,key in enumerate(('rain','gale','storm')):
        packed=bits[:,j*N//8:(j+1)*N//8]
        idx=np.flatnonzero(np.unpackbits(packed.any(0).astype(np.uint8)*255))
        values=np.unpackbits(packed[:,np.unique(idx//8)],axis=1).astype(bool)
        # Reconstruct the intervals, including continuous runs over season boundaries.
        threshold=(HEAVY,GALE,STORM)[j]
        highest=o['maxRate' if j==0 else 'windSpeed']
        seen=np.zeros((12,N),bool)
        seen[:,idx]=values.reshape(12,n,len(idx)).any(1)
        assert np.array_equal(seen,highest>=threshold)
        if j:
            assert np.array_equal(values,np.repeat(highest[:,idx]>=threshold,n,axis=0))
        left=values[0]
        right=values[-1]
        on=np.zeros_like(values)
        on[1:]=values[1:]&~values[:-1]
        for field,array in (('onsets',on),('hours',values)):
            expected=np.zeros_like(highest)
            expected[:,idx]=array.reshape(12,n,len(idx)).sum(1)*(dt if field=='hours' else 1)
            assert np.allclose(o[key+'_'+field],expected,atol=1e-8,rtol=0.)
        longest=np.zeros_like(highest)
        for cell,sequence in zip(idx,values.T,strict=True):
            ends=np.maximum.accumulate(np.where(sequence,-1,np.arange(len(sequence))))
            runs=np.arange(len(sequence))-ends
            longest[:,cell]=runs.reshape(12,n).max(1)*dt
        assert np.allclose(o[key+'_longest'],longest,rtol=0.,atol=1e-8)
        result[key]=dict(onsets=int(on.sum()),seasonBoundaryOnsets=int(on[::n].sum()),hours=float(values.sum()*dt),maxHours=float(longest.max()),
                         left=int(left.sum()),right=int(right.sum()),threshold=threshold)
    return result


def season(a,o,k,prev):
    row=a['seasons'][k]
    if (row['start']!=prev or (row['year'],row['season'])!=(1+k//4,k%4)
            or len(row['end'])!=64):
        raise ValueError('season sequence')
    if sorted(o)!=a['fields'] or sorted(o)!=sorted(row['means']):
        raise ValueError('coverage')
    sample={key:v[k].reshape(SHAPE) for key,v in o.items()}
    if not all(np.isfinite(v).all() and v.min()>=-1e-10 for v in sample.values()):
        raise ValueError('missing or negative quantity')
    if season_signature(sample)!=row['source'] or any(v.mean()!=row['means'][key] for key,v in sample.items()):
        raise ValueError('observation signature')
    stocks=row['stocks']
    total=a['W']['equivalentDepth']*KGM
    assert len(stocks)==9 and min(stocks.values())>=0 and 0<=row['worst']<=1e-9
    assert abs(sum(stocks.values())/total-1)<=1e-9 and abs(row['residual'])<=1e-9
    assert max(map(abs,row['balances'].values()))<1e-8
    assert row['basins']['lakeM3']<=row['basins']['capacityM3']*(1+1e-10)
    for key in ('snow','lake'):
        assert np.isclose(stocks[key],sample[key].mean(),atol=1e-10)
    return sample


def mass(o):
    assert np.allclose(o['precip'],o['rain']+o['snowfall'],rtol=0,atol=1e-9)
    assert np.allclose(np.diff(o['snow'],axis=0,prepend=0),
                       o['snowfall']-o['melt']-o['sublimation'],atol=2e-8,rtol=1e-11)
    assert np.allclose(o['heatUsed'],o['melt']*FUSION+LS*o['sublimation'],atol=1e-7,rtol=1e-11)
    assert np.all(o['heatUsed']<=o['sensible']+1e-6)
    assert np.all(o['convective']*LV<=o['availableEnergy']+1e-7)
    assert np.all(o['convective']<=o['condensation']+1e-8)
    assert np.all(o['evap']<=o['airDeficit']+1e-8)
    assert np.all(o['evap']>=o['lakeEvap']+o['filmEvap']-1e-8)
    assert np.allclose((o['terminal']+o['spill']).sum(1),o['returned'].sum(1),rtol=1e-10,atol=1e-8)
    for k in ('snowDays','lakeDays','streamDays'):
        assert np.max(o[k])<=90+1e-8
    assert o['activeSeconds'].max()<=90*DAY+1e-7


def reject(fn,*args):
    try:
        fn(*args)
    except ValueError:
        return
    raise AssertionError('failed to reject damaged evidence')


def load(p,y,seed,folder='joint',pinned=None):
    base=y/folder
    a=read(base/f'{seed}.json')
    match(p,seed,a)
    if pinned is not None and pinned!=fingerprint(a):
        raise ValueError('unrecognized evidence manifest')
    x,o=[unpack(base/f'{seed}-{suffix}.npz') for suffix in ('terrain','observations')]
    if not (season_signature(x)==a['staticHash'] and digest(x['z'])==a['support'] and
            digest(x['fineIds'],x['fineZ'])==a['regional']):
        raise ValueError('surface signature')
    if not all(v.shape==(12,N) for v in o.values()):
        raise ValueError('seasonal mesh')
    prev=a['seasons'][0]['start']
    series=[]
    for k in range(12):
        series.append(season(a,o,k,prev))
        prev=a['seasons'][k]['end']
    assert [yearly(p,series,x['z'].reshape(SHAPE),year) for year in (1,2,3)]==a['years']
    mass(o)
    return a,x,o


def interruption():
    from tempfile import TemporaryDirectory
    with TemporaryDirectory() as tmp:
        path=Path(tmp)/'proof.npz'
        data=dict(a=np.arange(1024))
        np.savez_compressed(path,**data)
        old=path.read_bytes()
        save(path,**data)
        assert old==path.read_bytes()
        def fail(fp):
            fp.write(b'incomplete')
            raise ValueError('injected')
        reject(publish,path,fail)
        assert old==path.read_bytes() and list(Path(tmp).iterdir())==[path]


def prove(p,d,y,seed,repeat=False):
    a,x,o=load(p,y,seed)
    inp=inputs(seed)
    if repeat:
        for ext in PARTS:
            assert (y/'joint'/f'{seed}{ext}').read_bytes()==(y/'repeat'/f'{seed}{ext}').read_bytes(),(seed,ext)
    r=generate(p,d,seed)
    assert r.proof==a['geology'] and r.centres==a['centres']
    reg=refine(p,r.grid())
    t=x['z'].reshape(SHAPE)
    flow,c,b,stats,n=atmosphere(p,t,inp['wind'])
    assert stats==a['flow'] and n==a['steps'] and stats['maxCFL']<=1 and stats['relativeError']<=1e-10
    g=grid(p,t,flow,(t<=0).astype(float))
    basin=Basins(p,t,g.down,g.wet)
    state=State.initial(np.maximum(-t,0)*KGM)
    assert signature(state,g,Clock(SHAPE))==a['seasons'][0]['start']
    fixed=dict(**r.fields,**r.contact,fineIds=reg['ids'],fineZ=reg['z'],
               down=g.down.ravel(),basins=basin.labels.ravel())
    assert sorted(fixed)==sorted(x)
    for k,v in x.items():
        assert v.dtype==fixed[k].dtype and np.array_equal(v,fixed[k]),k
    assert np.array_equal(o['wetFraction'],(x['z']<=0)|(o['lake']>0))
    assert np.array_equal(o['temperature'],np.stack([v.t.ravel() for v in c]*3))
    assert np.array_equal(o['windSpeed'],np.stack([v.speed.ravel() for v in c]*3))
    bits=unpack(y/'joint'/f'{seed}-weather.npz')['events']
    clock=events(a,o,bits)
    # Negative controls for actual records, not synthetic proof summaries.
    for field,v in [('version','atlas-3'),('seed',seed^1),('streams',{}),('W',{}),
                    ('levels',[3]),('snowExchange',False),('seasons',a['seasons'][1:])]:
        reject(match,p,seed,dict(a,**{field:v}))
    hist=a['seasons'][0]['start']
    reject(season,a,o,0,'broken')
    reject(season,a,{key:v for key,v in o.items() if key!='rain'},0,hist)
    for v in (np.nan,np.nextafter(o['rain'][0,0],np.inf)):
        change=o['rain'].copy()
        change[0,0]=v
        reject(season,a,dict(o,rain=change),0,hist)
    reject(events,a,o,bits[1:])
    reject(load,p,y,seed,'joint',fingerprint(dict(a,mode='trial')))
    assert clock_signature(bits[:32])==digest(bits[:32])
    result=dict(seed=seed,identity=fingerprint(a),clock=clock,verified=sorted(fixed),
                gridFlow=stats['relativeError'],maxCFL=stats['maxCFL'],
                worst=max(q['worst'] for q in a['seasons']),
                absChannel=max(abs(e) for q in a['seasons'] for e in q['balances'].values()),
                temperatures=True,regional=True,clockSource=True,continuity=12,negative=13,replay=repeat)
    return result


if __name__=='__main__':
    interruption()
    d,y=map(Path,sys.argv[1:3])
    p=Planet()
    for k in sys.argv[3:]:
        seed=int(k)
        stats=prove(p,d,y,seed,(y/'repeat'/f'{seed}.json').is_file())
        emit(y/'joint'/f'{seed}-proof.json',stats)
        print(seed,'verified',stats['identity'],stats['worst'],stats['clock']['rain'],flush=True)
