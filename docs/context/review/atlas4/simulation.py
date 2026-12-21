"""Headless Atlas-4 generator. Paired experiments never enter the strict route."""
import json
import hashlib
import resource
import sys
import time
from tempfile import NamedTemporaryFile
from pathlib import Path

import numpy as np
from settings import ROOTS, HOLDOUT, VERSION
from seeds import inputs
from pin import KM,DAY,SHAPE,digest
from sphere import Planet,N
from weather import State,grid,atmosphere
from basin import Basins,KGM
from region import refine
from crust import generate
from exchange4 import profiles, Clock
from hydro4 import integrate, signature, check_budget

MODES=('raw','joint','repeat','half','geometry','climate','oneLevel','noSnowExchange','twoKm','off','old')


def publish(path,write):
    path=Path(path)
    with NamedTemporaryFile(dir=path.parent,delete=False) as tmp:
        pending=Path(tmp.name)
        try:
            write(tmp)
            tmp.close()
            pending.replace(path)
        finally:
            pending.unlink(missing_ok=True)


def save(path,**values):
    publish(path,lambda fp:np.savez_compressed(fp,**values))


def emit(path,value):
    raw=json.dumps(value,ensure_ascii=False,allow_nan=False,indent=1)+'\n'
    publish(path,lambda fp:fp.write(raw.encode()))


def prepare(p,d,seed,mode,reference):
    if mode not in MODES:
        raise ValueError('unknown experiment')
    root=generate(p,d,seed)
    x=root.fields
    physical=x['z']
    if mode in ('climate','old'):
        if seed not in ROOTS:
            raise ValueError('Atlas-3 historical control only')
        with np.load(reference/'joint'/f'{seed}.npz') as prev:
            key=json.loads(str(prev['identity']))
            assert key['version']=='worldgen-v1-06a2m-atlas-3'
            assert key['streams']==inputs(seed)['streams'] and key['source']==root.proof['source']
            physical=prev['z']
    return root,physical.reshape(SHAPE)


def season_signature(data):
    return digest(*[data[k] for k in sorted(data)])


def clock_signature(events):
    # Same little-endian float64 preimage as pin.digest; bounded scratch space.
    if events.ndim!=2 or events.dtype!=np.uint8 or events.shape[1]!=3*N//8:
        raise ValueError('event bitset shape or type')
    h=hashlib.sha256(np.asarray(events.shape,dtype='<i8').tobytes())
    for i in range(0,len(events),32):
        h.update(np.asarray(events[i:i+32],dtype='<f8',order='C'))
    return h.hexdigest()


def yearly(p,series,z,year):
    q=slice((year-1)*4,year*4)
    annual=lambda k:np.sum([r[k] for r in series[q]],axis=0)
    rainfall=annual('precip')
    belt=(abs(p.lat.reshape(SHAPE))<np.radians(15))&(z<=0)
    wet=int(belt.sum())
    fast=annual('rain_hours')
    speed=max(r['windSpeed'].max() for r in series[q])
    return dict(year=year,mean=float(rainfall.mean()),peak=float(rainfall.max()),
                peakCell=int(rainfall.argmax()),peakRate=float(max(r['maxRate'].max() for r in series[q])),
                maxWind=float(speed),maxFallBound=float(max(r['fallSpeedBound'].max() for r in series[q])),
                warmStormHours=float(annual('storm_hours').sum()),heavyCells=int((fast>0).sum()),
                snowMean=float(series[q.stop-1]['snow'].mean()),snowfall=float(annual('snowfall').mean()),
                melt=float(annual('melt').mean()),sublimation=float(annual('sublimation').mean()),
                wet=wet,almostDry=int(np.sum(rainfall[belt]<1e-9)),hash=digest(rainfall))


def run(p,d,dest,seed,mode='joint',reference=None):
    start=time.monotonic()
    inp=inputs(seed)
    root,z=prepare(p,d,seed,mode,reference)
    combined=mode in ('raw','joint','repeat')
    out=dest/mode
    out.mkdir(exist_ok=True,parents=True)
    tag=out/str(seed)
    wind=inp['wind']
    flow,c,b,stats,n=atmosphere(p,z,wind)
    g=grid(p,z,flow,(z<=0).astype(float))
    basin=Basins(p,z,g.down,g.wet)
    if mode=='half':
        n*=2
    stats['maxCFL']=float(90*DAY/n*flow.rate.max())
    assert stats['maxCFL']<=1
    levels=(3,) if mode in ('oneLevel','geometry','old') else ((2,) if mode=='twoKm' else (1,2,3,4))
    air,parts=profiles(p,z,c,n,levels)
    if mode=='off':
        parts=[[]]*4
    snowExchange=mode not in ('noSnowExchange','geometry','old')
    state=State.initial(np.maximum(-z,0)*KGM)
    total=inp['W']['equivalentDepth']*KGM*N
    state.check(total)
    clock=Clock(SHAPE)
    log=[]
    arrays=[]
    print(seed,mode,'steps',n,flush=True)
    for k in range(12):
        j=k%4
        old=state.stocks()
        before=signature(state,g,clock)
        if log:
            assert before==log[-1]['end']
        obs,worst=integrate(state,g,c[j],b[j],n,basin,parts[j],air,clock,snowExchange,compensate=mode!='raw')
        check=check_budget(old,state,obs,total)
        masks=basin.report(state.lake)
        assert masks['lakeM3']<=masks['capacityM3']*(1+1e-10)
        log.append(dict(year=k//4+1,season=j,start=before,end=signature(state,g,clock),
                worst=worst/total,basins=masks,source=season_signature(obs),**check))
        if mode=='repeat' and k in (0,2):
            # Minimally restartable pre-transition evidence. Never used to drive a new root.
            save(str(tag)+f'-before-{k+1}.npz',**vars(state),active=g.active,
                 number=clock.number,elapsed=np.stack(clock.run),continuing=np.stack(clock.open))
        arrays.append(obs)
        if j==3:
            print(seed,mode,'year',k//4+1,round(time.monotonic()-start,1),flush=True)
    years=[yearly(p,arrays,z,year) for year in (1,2,3)]
    result=dict(version=VERSION,mode='joint' if combined else mode,seed=seed,profile=inp['profileHash'],
                streams=inp['streams'],W=inp['W'],area=p.area,mesh=p.hash,
                support=digest(z.ravel()),flow=stats,steps=n,levels=list(levels) if mode!='off' else [],
                snowExchange=snowExchange,years=years,seasons=log)
    if mode!='raw':
        result['heatAccumulator']='Kahan'
    if combined:
        reg=refine(p,root.grid())
        x=root.fields
        fixed=dict(**x,fineIds=reg['ids'],fineZ=reg['z'],down=g.down.ravel(),basins=basin.labels.ravel(),
                   gap=root.contact['gap'],shear=root.contact['shear'])
        events=np.stack(clock.history)
        assert events.shape==(12*n,3*N//8)
        result.update(geology=root.proof,centres=root.centres,regional=digest(reg['ids'],reg['z']),
                      staticHash=season_signature(fixed),events=clock_signature(events),fields=sorted(arrays[0]))
        save(str(tag)+'-terrain.npz',**fixed)
        save(str(tag)+'-weather.npz',events=events)
        save(str(tag)+'-observations.npz',
                            **{k:np.stack([r[k].ravel() for r in arrays]) for k in result['fields']})
    else:
        selected=('precip','saturation','snow','sublimation','evap','melt','runoff','convective')
        save(str(tag)+'-trial.npz',z=z.ravel(),
                            **{k:np.stack([r[k].ravel() for r in arrays]) for k in selected})
    emit(tag.with_suffix('.json'),result)
    print(seed,mode,'seconds',round(time.monotonic()-start,3),'rssKiB',
          resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,'years',years[-1],flush=True)


if __name__=='__main__':
    d,dest,reference=map(Path,sys.argv[1:4])
    mode=sys.argv[4]
    batch=sys.argv[5:]
    if not batch:
        raise SystemExit('supply at least one uint32 root or roots/holdout')
    seeds=list(ROOTS) if batch==['roots'] else (list(HOLDOUT) if batch==['holdout'] else list(map(int,batch)))
    if len(set(seeds))!=len(seeds):
        raise SystemExit('duplicate world')
    p=Planet()
    for seed in seeds:
        run(p,d,dest,seed,mode,reference)
