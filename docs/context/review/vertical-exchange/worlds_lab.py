"""Parameterized vertical exchange. Never write into a game package."""
import json,sys,time,hashlib,subprocess
from pathlib import Path
import numpy as np
from pin import HERE,BASE,setup,DAY,KM,DX,PAIRS,digest
from vertical import lower_fraction,Layers,integrate
from experiment import stats


def sha(b):
    return hashlib.sha256(b).hexdigest()


def wire(obj):
    return json.dumps(obj,separators=(',',':'),allow_nan=False).encode()


def publication(s,cols,k,grid,r):
    warm=cols[k].t>=273.15
    values=dict(r,snow=s.snow,film=warm*s.land,open=warm*s.liquid,
                wetFraction=grid.wet,saturation=r['rh'])
    for key in ('precip','returned','rh'):
        del values[key]
    return dict(index=k,data={key:x.ravel().tolist() for key,x in values.items()})


def run(d,t,i,mode):
    start=time.monotonic()
    ref,g,cols,st,z,l,a=setup(d,i,mode=='seam')
    seed=ref['info']['seed']
    assert mode in ('wall','seam','half','slow','repeat','fast')
    tau={'fast':0,'slow':10000}.get(mode,1000)
    n=ref['steps']*(2 if mode=='half' else 1)
    height=np.maximum(0,z)*KM
    weights=lower_fraction(height,l,cols,a)
    state=Layers.split(st,weights[0])
    total=ref['info']['kgPerM2']*a.size
    initial=state.signature()
    seasons=[]
    trace=[]
    peaks=[]
    for y in range(3):
        annual={}
        for k,c in enumerate(cols):
            before=state.signature()
            assert before==(trace[-1]['end'] if trace else initial)
            q=state.vapor+state.upper
            r,worst=integrate(state,g,c,weights[k],n,tau)
            residual=state.check(total)
            err=float((state.vapor+state.upper-q+r['precip']-r['evap']).mean())
            assert abs(err)<1e-8 and worst/total<1e-9
            assert np.allclose(r['rain']+r['snowfall'],r['precip'])
            assert np.all((r['rh']>=0)&(r['rh']<=1+1e-12))
            stocks={k:v/a.size for k,v in state.stocks().items()}
            trace.append(dict(year=y+1,season=k,start=before,end=state.signature(),
                residual=residual/total,worst=worst/total,airWaterError=err,stocks=stocks,
                means={k:float(v.mean()) for k,v in r.items()},
                endFilm=float((state.land*(c.t>=273.15)).mean()),
                endOpen=float((state.liquid*(c.t>=273.15)).mean())))
            if y==2:
                for key in ('precip','snowfall','rain','melt','rh','snowDays','evap','demand'):
                    annual[key]=annual.get(key,0.)+r[key]
                if mode in ('wall','repeat'):
                    seasons.append(publication(state,cols,k,g,r))
                peaks.append((state.vapor+state.upper).copy())
    p=annual['precip']
    old=np.load(t/'wall'/f'{seed}.npz')
    prev=old['precip']
    if mode=='fast':
        assert np.allclose(prev,p,atol=1e-8,rtol=1e-9)
    record=dict(seed=seed,tau=tau,steps=n,boundary='seam' if mode=='seam' else 'wall',
        source=ref['info'],carrier=ref['meta'],airBound=ref['air']['relativeBound'],trace=trace,
        stats=stats(p),baseline=stats(prev),snowMax=float(state.snow.max()),rainHash=digest(p),
        relativeToBaseline=float(np.abs(p-prev).sum()/prev.sum()))
    if mode in ('half','slow','seam'):
        control=np.load(t/'wall-v'/f'{seed}.npz')['precip']
        record['relativeToWall']=float(np.abs(p-control).sum()/control.sum())
    record['altitude']=[]
    for low,high in ((0,1),(1,2),(2,3),(3,4),(4,20)):
        mask=(height>=low)&(height<high)
        record['altitude'].append(dict(minKm=low,maxKm=high,n=int(mask.sum()),
            share=float(p[mask].sum()/p.sum()),previous=float(prev[mask].sum()/prev.sum())))
    if i==0:
        coords=[tuple(x['yx']) for x in json.loads((HERE/'evidence/profile.json').read_bytes())['section']]
        record['section']=[dict(yx=k,P=p[k],qEnds=[float(q[k]) for q in peaks]) for k in coords]
        record['leeMean']=float(np.mean([q[k] for q in peaks for k in coords[9:]]))
    if seasons:
        folder=t/('obs' if mode=='wall' else 'obs2')
        folder.mkdir(exist_ok=True)
        schema=json.loads(subprocess.check_output(['node','-e',
            'process.stdout.write(JSON.stringify(require(process.argv[1]).series))',str(HERE/'interface.cjs')]))
        identity=dict(model='pressure-fractions.v1',width=256,height=128,dx=DX,year=3,
            tau=tau,steps=n,boundary='wall',seed=seed,source=ref['info']['source'],
            terrain=ref['info']['final'],flux=ref['meta']['fluxHash'],start=trace[8]['start'],
            end=trace[-1]['end'],streams=sha(wire(PAIRS[i]['integrated']['streams'])))
        packet=wire(dict(version='06a2l.physical-climate.v1',identity=identity,
                         area='total_cell',days=90,schema=schema,seasons=seasons))
        record['checkpoint']=dict(identity=identity,sha256=sha(packet))
        (folder/f'{seed}.json').write_bytes(packet)
        (folder/f'{seed}-pin.json').write_bytes(wire(record['checkpoint']))
    dest=t/(mode+'-v')
    dest.mkdir(exist_ok=True)
    (dest/f'{seed}.json').write_text(json.dumps(record,allow_nan=False,indent=1)+'\n')
    np.savez_compressed(dest/f'{seed}.npz',**annual,height=height,snow=state.snow,film=state.land)
    print(seed,mode,round(time.monotonic()-start,2),record['relativeToBaseline'],record['stats']['peak'],flush=True)


if __name__=='__main__':
    for i in sys.argv[4:]:
        run(Path(sys.argv[1]),Path(sys.argv[2]),int(i),sys.argv[3])
