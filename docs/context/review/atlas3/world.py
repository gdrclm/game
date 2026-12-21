"""Three years of continuous integration, no admission or selection."""
import json,sys,time,resource
from pathlib import Path
import numpy as np
from pin import KM,DAY,PAIRS,SHAPE,digest
from sphere import Planet,N
from weather import State,grid,atmosphere,ZERO
from convective import profiles,integrate
from heritage import build,LAB as VERSION
from basin import Basins,KGM
from region import refine
from observations import ORDER
EXTRA=("convective","starts","activeSeconds")


def summary(p,z):
    k=int(np.ceil(.01*N))
    alt=np.maximum(0,z)*KM
    return dict(mean=float(p.mean()),peak=float(p.max()),peakYX=list(map(int,np.unravel_index(p.argmax(),SHAPE))),
        top328=float(np.sort(p.ravel())[-k:].sum()/p.sum()),massKg=float(p.sum()*PLANET.area),
        altitudeShares=[float(p[(alt>=l)&(alt<h)].sum()/p.sum()) for l,h in zip([0,1,2,3,4],[1,2,3,4,20])],
        hash=digest(p))


def run(d,t,i,mode):
    clock=time.monotonic()
    p=PLANET
    geo=build(p,d,i)
    z=geo['z']
    w=PAIRS[i]['integrated']
    seed=w['seed']
    raw=json.loads((d/'causal-slip'/'i'/f'{seed}-natural.json').read_bytes())
    assert raw['streams']==w['streams'] and raw['axes']==w['axes']
    assert mode in ('joint','repeat','half','off','warmFall','wind')
    f,c,b,flow,n=atmosphere(p,z,raw['fields']['prevailingWindField'],legacy=mode=='wind')
    g=grid(p,z,f,(z<=0).astype(float))
    down=g.down
    basin=Basins(p,z,down,g.wet)
    reg=refine(p,geo)
    source=geo['report']
    if mode=='half':
        n*=2
    if mode=='wind':
        reference=atmosphere(p,z,raw['fields']['prevailingWindField'])[-1]
        assert reference>=n, 'need a common stable step'
        n=reference
    if mode in ('half','wind'):
        flow['maxCFL']=float(90*DAY/n*f.rate.max())
    thermal=profiles(p,z,c,n)
    if mode=='off':
        thermal=[(trigger,frac*0) for trigger,frac in thermal]
    print(seed,mode,n,flush=True)
    state=State.initial(np.maximum(-z,0)*KGM)
    total=source['W']*KGM*N
    state.check(total)
    identity=dict(version=VERSION,seed=seed,streams=w['streams'],source=source['source'],terrain=source['z'],
        flux=flow['flux'],mesh=p.hash,steps=n,year=3,days=90)
    rows=[]
    years=[]
    final=[]
    for year in range(1,4):
        annual=np.zeros(SHAPE)
        for k,col in enumerate(c):
            before=digest(*vars(state).values(),getattr(g,'active',np.zeros(SHAPE,bool)))
            assert not rows or before==rows[-1]['end']
            if year==3 and k==0:
                identity['start']=before
                if mode in ('joint','repeat'):
                    g.history=[]
                    initialActive=np.packbits(g.active)
            prev=state.stocks()
            r,worst=integrate(state,g,col,b[k],n,basin,thermal[k],
                fall=300. if mode=='warmFall' else 1000.)
            residual=state.check(total)
            stocks=state.stocks()
            delta={key:(stocks[key]-prev[key])/N for key in stocks}
            m={key:float(v.mean()) for key,v in r.items()}
            errors=dict(vapor=delta['vapor']+delta['upper']+m['condensation']-m['evap'],
                suspended=delta['cloud']-m['condensation']+m['conversion'],
                falling=delta['falling']-m['conversion']+m['precip'],
                snow=delta['snow']-m['snowfall']+m['melt'],
                liquid=delta['liquid']+delta['land']+delta['stream']+delta['lake']+m['evap']-m['rain']-m['melt'])
            assert max(map(abs,errors.values()))<1e-8
            assert np.allclose(r['rain']+r['snowfall'],r['precip'],atol=1e-10,rtol=1e-12)
            rows.append(dict(year=year,season=k,start=before,end=digest(*vars(state).values(),g.active),means=m,
                stocks={j:v/N for j,v in stocks.items()},residual=residual/total,worst=worst/total,
                balances=errors,peakSnow=float(state.snow.max()),basins=basin.report(state.lake)))
            annual+=r['precip']
            if year==3:
                warm=col.t>=ZERO
                sat=r['rh']
                assert sat.min()>=0 and sat.max()<=np.nextafter(1.,np.inf)
                fields=dict(saturation=np.minimum(sat,1.),snow=state.snow.copy(),film=warm*state.land,
                    open=warm*state.liquid,wetFraction=np.maximum(g.wet,state.lake>0),temperature=col.t,lake=state.lake.copy())
                for key in ('rain','snowfall','melt','runoff','demand','evap','snowDays','spill','terminal','inundated',*EXTRA):
                    fields[key]=r[key]
                final.append(fields)
        years.append(summary(annual,z))
    identity['end']=rows[-1]['end']
    packet={key:np.stack([f[key].ravel() for f in final]) for key in ORDER}
    extra={key:np.stack([f[key].ravel() for f in final]) for key in EXTRA}
    result=dict(convection=digest(*extra.values()),identity=identity,W=source['W'],initialKgM2=total/N,geology=source,regional=digest(reg['ids'],reg['z']),area=p.area,flow=flow,
        mode='joint' if mode=='repeat' else mode,observationHash=digest(*packet.values()),
        years=years,seasons=rows,initial=rows[0]['start'])
    dest=t/mode
    dest.mkdir(exist_ok=True)
    if hasattr(g,'history'):
        np.savez_compressed(dest/f'{seed}-events.npz',initial=initialActive,active=np.stack(g.history))
    np.savez_compressed(dest/f'{seed}.npz',**packet,**extra,identity=json.dumps(identity,allow_nan=False),
        seed=seed,area=p.area,z=z.ravel(),down=down.ravel(),neighbors=p.neighbors,
        fineIds=reg['ids'],fineZ=reg['z'],basins=basin.labels,**{k:geo[k] for k in geo if k not in ('report','z')})
    (dest/f'{seed}.json').write_text(json.dumps(result,allow_nan=False,indent=1)+'\n')
    print(seed,mode,'time',round(time.monotonic()-clock,3),'rssKiB',resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
          'peak',years[-1]['peak'],flush=True)


if __name__=='__main__':
    PLANET=Planet()
    d,t=map(Path,sys.argv[1:3])
    for i in sys.argv[4:]:
        run(d,t,int(i),sys.argv[3])
