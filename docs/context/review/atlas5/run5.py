"""Headless physical path. All comparisons with older worlds happen outside this path."""
import time
import sys
import resource
from pathlib import Path
import numpy as np
from lab5 import VERSION
from simulation import (inputs,generate,refine,Planet,N,SHAPE,KGM,State,Clock,grid,Basins,
                        digest,signature,season_signature,check_budget,clock_signature,yearly,emit,save)
from calendar5 import Schedule,METHODS
from seasons5 import advance
from proof4 import mass,events,fingerprint


def label(method,refinement):
    if method not in METHODS or type(refinement) is not int or refinement not in (1,2,4):
        raise ValueError('unknown variant')
    return f'{method}-{refinement}'


def prepare(p,d,seed,method,refinement):
    inp=inputs(seed)
    root=generate(p,d,seed)
    x=root.fields
    z=x['z'].reshape(SHAPE)
    driver=Schedule(p,z,inp['wind'],method,refinement)
    g=grid(p,z,driver.flow,(z<=0).astype(float))
    basin=Basins(p,z,g.down,g.wet)
    state=State.initial(np.maximum(-z,0)*KGM)
    total=inp['W']['equivalentDepth']*KGM*N
    state.check(total)
    reg=refine(p,root.grid())
    fixed=dict(**x,**root.contact,fineIds=reg['ids'],fineZ=reg['z'],
               down=g.down.ravel(),basins=basin.labels.ravel())
    manifest=dict(version=VERSION,mode=label(method,refinement),seed=seed,profile=inp['profileHash'],
                streams=inp['streams'],W=inp['W'],area=p.area,mesh=p.hash,forcing=driver.summary(),
                support=digest(z.ravel()),flow=driver.stats,steps=driver.n,levels=[1,2,3,4],
                snowExchange=True,heatAccumulator='Kahan',geology=root.proof,centres=root.centres,
                regional=digest(reg['ids'],reg['z']),staticHash=season_signature(fixed))
    return manifest,state,Clock(SHAPE),g,basin,driver,fixed


def run(p,d,folder,seed,method,refinement,*,observer=None):
    start=time.monotonic()
    manifest,s,clock,g,basin,driver,fixed=prepare(p,d,seed,method,refinement)
    if observer is not None:
        s=observer.attach(s,clock,g,driver)
    folder.mkdir(exist_ok=True,parents=True)
    tag=folder/str(seed)
    z=fixed['z'].reshape(SHAPE)
    total=manifest['W']['equivalentDepth']*KGM*N
    print(seed,manifest['mode'],'steps',driver.n,flush=True)
    rows=[]
    series=[]
    thermal=[]
    for j in range(12):
        before=signature(s,g,clock)
        if rows:
            assert before==rows[-1]['end']
        stocks=s.stocks()
        obs,worst,span=advance(s,g,basin,clock,driver,j%4)
        checks=check_budget(stocks,s,obs,total)
        masks=basin.report(s.lake)
        assert masks['lakeM3']<=masks['capacityM3']*(1+1e-10)
        assert worst/total<=1e-9
        series.append(obs)
        thermal.append(span)
        rows.append(dict(year=j//4+1,season=j%4,start=before,end=signature(s,g,clock),worst=worst/total,
                         basins=masks,source=season_signature(obs),**checks))
        print(seed,j+1,'rain',round(float(obs['maxRate'].max()),4),int(obs['rain_onsets'].sum()),
              'elapsed',round(time.monotonic()-start,1),flush=True)
    years=[yearly(p,series,z,year) for year in (1,2,3)]
    timeline={k:np.stack([r[k].ravel() for r in thermal]) for k in thermal[0]}
    data={k:np.stack([r[k].ravel() for r in series]) for k in series[0]}
    bits=np.stack(clock.history)
    manifest.update(years=years,seasons=rows,events=clock_signature(bits),fields=sorted(data),
                    windows=season_signature(timeline))
    mass(data)
    episodes=events(manifest,data,bits)
    save(str(tag)+'-terrain.npz',**fixed)
    save(str(tag)+'-weather.npz',events=bits)
    save(str(tag)+'-observations.npz',**data)
    save(str(tag)+'-timing.npz',**timeline)
    emit(tag.with_suffix('.json'),manifest)
    print(seed,manifest['mode'],'seconds',round(time.monotonic()-start,3),'rssKiB',
          resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,'id',fingerprint(manifest),episodes['rain'],flush=True)
    if observer is not None:
        observer.write(tag,manifest,data,timeline)
    return manifest


if __name__=='__main__':
    d,q=map(Path,sys.argv[1:3])
    method=sys.argv[3]
    refinement=int(sys.argv[4])
    keys=list(map(int,sys.argv[5:]))
    if not keys or len(set(keys))!=len(keys):
        raise SystemExit('Pass distinct uint32 seeds')
    p=Planet()
    target=q/label(method,refinement)
    for seed in keys:
        run(p,d,target,seed,method,refinement)
