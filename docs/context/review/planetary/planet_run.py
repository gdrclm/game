"""worldgen-v1-06a2m-atlas-1. Read-only L inheritance, no canonical generator hook."""
import json,sys,time,resource
from types import SimpleNamespace
from pathlib import Path
import numpy as np
from pin import setup,KM,DAY,PAIRS,SHAPE,columns,digest
from vertical import lower_fraction,ZERO
from sphere import Planet,Flow,N
from cloud import Cloud,integrate

VERSION='worldgen-v1-06a2m-atlas-1'
HERE=Path(__file__).resolve().parent


def inputs(p,d,i):
    ref,g,cols,initial,z,_,_=setup(d,i)
    seed=ref["info"]["seed"]
    w=json.loads((d/"causal-slip"/"i"/f"{seed}-natural.json").read_bytes())["fields"]["prevailingWindField"]
    u,v=[np.asarray(w[k+'Values']) for k in ('x','y')]
    speed=cols[0].speed
    wind=(p.east*u[:,None]+p.south*v[:,None])*(speed.ravel()/np.hypot(u,v))[:,None]
    thermal=(1-(abs(p.lat)/(np.pi/2))**1.18).reshape(SHAPE)
    # The archived AFGL interpolation splits seasons at the last northern row.
    assert thermal[:,0].argmax()==63
    assert np.array_equal(p.lat>=0,np.arange(N)//256<64)
    h=np.maximum(0,z)*KM
    a,c=columns(h,thermal,speed)
    b=lower_fraction(h,thermal,c,a)
    q,info=p.project(a,wind)
    flow=Flow(p,a,q)
    down,tau=p.drainage(z)
    donors=np.flatnonzero(down>=0)
    grid=SimpleNamespace(flow=flow,donor=donors,receiver=down.ravel()[donors],
                         wet=g.wet,water=z<=0,sink=(down<0)&(z>0),tau=tau)
    n=int(np.ceil(90*DAY/min(flow.limit,DAY/4)))
    dt=90*DAY/n
    adv,_=flow.advance(a,dt)
    err=float(np.max(abs(adv/a-1)))
    assert err<1e-10
    info.update(A=digest(a),relativeError=err,maxCFL=float(dt*flow.rate.max()),
        drainage=digest(down,tau),drainageSeam=int(((donors%256//128)!=(grid.receiver%256//128)).sum()),
        T=digest(*[k.t for k in c]),wind=digest(wind))
    return ref,grid,c,b,initial,z,down,info,n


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
    ref,g,c,b,initial,z,down,flow,n=inputs(p,d,i)
    w=PAIRS[i]['integrated']
    seed=w['seed']
    assert mode in ('planet','repeat','fast','half')
    if mode=='half':
        n*=2
    print(seed,mode,n,flush=True)
    state=Cloud.split(initial,b[0])
    source=ref['info']
    total=source['kgPerM2']*N
    state.check(total)
    identity=dict(version=VERSION,seed=seed,streams=w['streams'],source=source['source'],terrain=source['final'],
        flux=flow['flux'],mesh=p.hash,steps=n,year=3,days=90)
    rows=[]
    years=[]
    final=[]
    for year in range(1,4):
        annual=np.zeros(SHAPE)
        for k,col in enumerate(c):
            before=state.signature()
            assert not rows or before==rows[-1]['end']
            if year==3 and k==0:
                identity['start']=before
            prev=state.stocks()
            r,worst=integrate(state,g,col,b[k],n,1000,fast=mode=='fast')
            residual=state.check(total)
            stocks=state.stocks()
            delta={key:(stocks[key]-prev[key])/N for key in stocks}
            m={key:float(v.mean()) for key,v in r.items()}
            errors=dict(vapor=delta['vapor']+delta['upper']+m['condensation']-m['evap'],
                suspended=delta['cloud']-m['condensation']+m['conversion'],
                falling=delta['falling']-m['conversion']+m['precip'],
                snow=delta['snow']-m['snowfall']+m['melt'],
                liquid=delta['liquid']+delta['land']+delta['stream']+m['evap']-m['rain']-m['melt'])
            assert max(map(abs,errors.values()))<1e-8
            assert np.allclose(r['rain']+r['snowfall'],r['precip'],atol=1e-10,rtol=1e-12)
            rows.append(dict(year=year,season=k,start=before,end=state.signature(),means=m,
                stocks={j:v/N for j,v in stocks.items()},residual=residual/total,worst=worst/total,
                balances=errors,peakSnow=float(state.snow.max())))
            annual+=r['precip']
            if year==3:
                warm=col.t>=ZERO
                sat=r['rh']
                assert sat.min()>=0 and sat.max()<=np.nextafter(1.,np.inf)
                fields=dict(saturation=np.minimum(sat,1.),snow=state.snow.copy(),film=warm*state.land,
                    open=warm*state.liquid,wetFraction=g.wet,temperature=col.t)
                for key in ('rain','snowfall','melt','runoff','demand','evap','snowDays'):
                    fields[key]=r[key]
                final.append(fields)
        years.append(summary(annual,z))
    identity['end']=state.signature()
    packet={key:np.stack([f[key].ravel() for f in final]) for key in final[0]}
    result=dict(identity=identity,W=source['W'],initialKgM2=source['kgPerM2'],area=p.area,flow=flow,
        mode='planet' if mode=='repeat' else mode,observationHash=digest(*packet.values()),
        years=years,seasons=rows,initial=rows[0]['start'])
    dest=t/mode
    dest.mkdir(exist_ok=True)
    np.savez_compressed(dest/f'{seed}.npz',**packet,identity=json.dumps(identity,allow_nan=False),
        seed=seed,area=p.area,z=z.ravel(),down=down.ravel(),neighbors=p.neighbors)
    (dest/f'{seed}.json').write_text(json.dumps(result,allow_nan=False,indent=1)+'\n')
    print(seed,mode,'time',round(time.monotonic()-clock,3),'rssKiB',resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
          'peak',years[-1]['peak'],flush=True)


if __name__=='__main__':
    PLANET=Planet()
    d,t=map(Path,sys.argv[1:3])
    for i in sys.argv[4:]:
        run(d,t,int(i),sys.argv[3])
