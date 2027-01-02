"""Laboratory climate on a sealed laboratory surface only. No fallback to a historical generator."""
import time
import sys
import resource
from pathlib import Path
import numpy as np
from simulation import (inputs,Planet,N,SHAPE,KGM,State,Clock,grid,Basins,
                        digest,signature,season_signature,check_budget,clock_signature,yearly,emit,save)
from seasons5 import advance
from proof4 import mass,events,fingerprint,season
from ground import read_solid
from transit import Transit
from condensable import Limited
from air_record import Witness
from duration import Measure


def prepare(p,base,s,*,r,segments,refinement,profile=False,arm=None):
    m,x=read_solid(base,s)
    inp=inputs(s)
    if not (inp['W']==m['W'] and inp['streams']==m['streams'] and m['mesh']==p.hash
            and m['area']==p.area and m['profile']==inp['profileHash']):
        raise ValueError('mismatched physical context')
    z=x['z'].reshape(SHAPE)
    cls=Limited if profile else Transit
    label='sill' if profile else 'layer'
    kwargs={}
    observer=Witness
    if arm is not None:
        from marine_column import Transport,PartitionWitness
        if not profile:
            raise ValueError('column tests require measured face transport')
        cls,observer,label=Transport,PartitionWitness,arm
        kwargs['arm']=arm
    driver=cls(p,z,inp['wind'],r=r,segments=segments,refinement=refinement,**kwargs)
    g=grid(p,z,driver.flow,(z<=0).astype(float))
    basin=Basins(p,z,g.down,g.wet)
    state=State.initial(np.maximum(-z,0)*KGM)
    total=inp['W']['equivalentDepth']*KGM*N
    state.check(total)
    clock=Clock(SHAPE)
    witness=observer()
    active=witness.attach(state,clock,g,driver)
    fixed=dict(**x,down=g.down.ravel(),basins=basin.labels.ravel())
    manifest=dict(**{k:m[k] for k in ('seed','profile','streams','W','area','mesh','geology','centres')},
                  version=driver.summary()['version'],mode=f'{label}-{r}-{segments}-{refinement}',origin=fingerprint(m),
                  forcing=driver.summary(),support=digest(z.ravel()),flow=driver.stats,steps=driver.n,
                  levels=[1,2,3,4],snowExchange=True,heatAccumulator='Kahan',
                  regional=m['fine'],staticHash=season_signature(fixed))
    return manifest,active,clock,g,basin,driver,fixed,witness


def run(p,base,s,*,r=2,segments=16,refinement=1,destination=None,profile=False,ticks=False,arm=None,paired=False):
    if paired and not profile:
        raise ValueError('paired intervals require a measured column')
    if arm is not None and not ticks:
        raise ValueError('observed marine runs require the exact activity clock')
    start=time.monotonic()
    m,state,clock,g,basin,driver,x,witness=prepare(p,base,s,r=r,segments=segments,refinement=refinement,profile=profile,arm=arm)
    if paired:
        from root_sections import Pair
        driver.flow.pair=Pair(driver.flow.column,driver.flow.link)
    if ticks:
        if not profile:
            raise ValueError('use the separately versioned profile experiment')
        m['mode']+='-ticks'
        witness.ticks=Measure(g,driver.n)
    folder=destination if destination is not None else base/m['mode']
    folder.mkdir(exist_ok=True,parents=True)
    tag=folder/str(s)
    if tag.with_suffix('.json').exists():
        raise FileExistsError('Refusing to overwrite an existing version. Use a new folder for a replay.')
    print(s,m['mode'],driver.n,'steps per quarter',flush=True)
    rows,series,thermal=[],[],[]
    z=x['z'].reshape(SHAPE)
    total=m['W']['equivalentDepth']*KGM*N
    for j in range(12):
        before=signature(state,g,clock)
        if rows:
            assert before==rows[-1]['end']
        stocks=state.stocks()
        obs,worst,span=advance(state,g,basin,clock,driver,j%4)
        if ticks:
            witness.ticks.commit(j,obs)
        checks=check_budget(stocks,state,obs,total)
        masks=basin.report(state.lake)
        assert masks['lakeM3']<=masks['capacityM3']*(1+1e-10) and worst/total<=1e-9
        series.append(obs)
        thermal.append(span)
        rows.append(dict(year=j//4+1,season=j%4,start=before,end=signature(state,g,clock),worst=worst/total,
                         basins=masks,source=season_signature(obs),**checks))
        print(s,j+1,'mean',round(float(obs['precip'].mean()),2),'peak',round(float(obs['precip'].max()),2),
              'events',int(obs['rain_onsets'].sum()),'elapsed',round(time.monotonic()-start,1),flush=True)
    years=[yearly(p,series,z,year) for year in (1,2,3)]
    timeline={k:np.stack([r[k].ravel() for r in thermal]) for k in thermal[0]}
    data={k:np.stack([r[k].ravel() for r in series]) for k in series[0]}
    bits=np.stack(clock.history)
    m.update(years=years,seasons=rows,events=clock_signature(bits),fields=sorted(data),
             windows=season_signature(timeline))
    if ticks:
        m['activityClock']=witness.ticks.proof()
    mass(data)
    episodes=events(m,data,bits)
    fields,atm,proof=witness.finish(m,data,timeline)
    for k,row in enumerate(rows):
        season(m,data,k,rows[k-1]['end'] if k else row['start'])
    save(str(tag)+'-terrain.npz',**x)
    save(str(tag)+'-weather.npz',events=bits)
    save(str(tag)+'-observations.npz',**data)
    save(str(tag)+'-timing.npz',**timeline)
    save(str(tag)+'-chronology.npz',**fields)
    save(str(tag)+'-atmosphere.npz',**atm)
    if arm is not None:
        save(str(tag)+'-parts.npz',**witness.parts)
    emit(str(tag)+'-chronology.json',proof)
    emit(tag.with_suffix('.json'),m)
    print(s,m['mode'],'seconds',round(time.monotonic()-start,3),'rssKiB',
          resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,'id',fingerprint(m),episodes['rain'],flush=True)
    return m


if __name__=='__main__':
    import argparse
    parser=argparse.ArgumentParser()
    parser.add_argument('base',type=Path)
    parser.add_argument('seeds',type=int,nargs='+')
    parser.add_argument('--r',type=int,default=2)
    parser.add_argument('--segments',type=int,default=16)
    parser.add_argument('--refinement',type=int,default=1)
    parser.add_argument('--destination',type=Path)
    parser.add_argument('--profile',action='store_true')
    parser.add_argument('--ticks',action='store_true')
    parser.add_argument('--arm',choices=('partition','contact','coupled'))
    args=vars(parser.parse_args())
    seeds=args.pop('seeds')
    assert all(0<=s<2**32 for s in seeds) and len(seeds)==len(set(seeds))
    p=Planet()
    for s in seeds:
        run(p,s=s,**args)
