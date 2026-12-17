"""Air-balanced L rerun, cold missing values and explicitly partial D intervention."""
import json,sys,time
from pathlib import Path
from hashlib import sha256
import numpy as np
from carrier import HERE,project,columns,cold,DAY,ZERO,digest
from worlds import model,SHAPE,DX,N,KM,PAIRS
import cycle
from cycle import season


def stats(p):
    bounds=np.zeros_like(p,bool)
    bounds[:,[0,-1]]=True
    border=bounds.copy()
    border[[0,-1]]=True
    return dict(mean=float(p.mean()),p50_90_99_999=np.percentile(p,[50,90,99,99.9]).tolist(),
        top328=float(np.sort(p.ravel())[-328:].sum()/p.sum()),
        edgeX=float(p[bounds].sum()/p.sum()),border=float(p[border].sum()/p.sum()),
        peak=float(p.max()),interior=float(p[~border].max()),
        peakYX=list(map(int,np.unravel_index(p.argmax(),SHAPE))))


def run(src,out,i,mode):
    start=time.monotonic()
    info,g,original,s,z,fields=model(src/'causal-slip',i)
    seed=info['seed']
    base=out/'base'
    old=json.loads((base/f'{seed}.json').read_bytes())
    assert old==json.loads((HERE.parent/'water-cycle/evidence'/f'{seed}.json').read_bytes())
    assert old['info']==info and s.signature()==old['initial']
    o=np.load(base/f'{seed}.npz')
    def values(k):
        return np.array(fields[k]['values']).reshape(SHAPE)
    a,cols=columns(np.maximum(z,0)*KM,values('latitudeBandBaselineField'),original[0].speed)
    wind=fields['prevailingWindField']
    u,v=[np.asarray(wind[k+'Values']).reshape(SHAPE) for k in ('x','y')]
    speed=original[0].speed/np.hypot(u,v)
    f,meta=project(a,u*speed,v*speed,DX,mode=='seam')
    assert all(np.array_equal(c.t,d.t) for c,d in zip(cols,original))
    g.flow=f
    # Hold the integer time partition across wall and seam variants.
    other,_=project(a,u*speed,v*speed,DX,mode!='seam')
    n=int(np.ceil(90*DAY/min(f.limit,other.limit,DAY/4)))
    if mode=='half':
        n*=2
    dt=90*DAY/n
    b,export=f.advance(a,dt)
    assert export==0
    err=float(np.max(abs(b/a-1)))
    # Row-sum bound for the repeated positive operator in the A-weighted norm.
    bound=float(np.expm1(12*(n+1)*np.log1p(err)))
    assert bound<1e-10,(n,bound,err,meta)
    if mode=='replay':
        refA,refCols=columns(z*0,values('latitudeBandBaselineField'),original[0].speed)
        exposure=[]
        diagnostic=dict(shift=np.zeros_like(z),fixed=np.zeros_like(z),noHeight=np.zeros_like(z))
    history=[]
    inventory=info['kgPerM2']*N
    maps=dict(z=z,A=a,old=o['precip'])
    for year in range(3):
        sums={}
        for k,col in enumerate(cols):
            initial=s.signature()
            q=s.vapor.copy()
            if history:
                assert initial==history[-1]['end']
            if mode=='replay' and year==2:
                # A non-interacting monitor at the receiver. Freeze actual
                # arrivals; vary only the saturation ratio of the receiver.
                limit=a*(refCols[k].capacity/refA)
                step=cycle.air
                def monitor(flow,stepdt,incoming,cap,liquid,fraction):
                    result=step(flow,stepdt,incoming,cap,liquid,fraction)
                    vapor,_,fall,_=result
                    dew=np.maximum(0,incoming-cap)
                    direct=fall-dew
                    diagnostic['shift']+=dew
                    diagnostic['fixed']+=direct
                    diagnostic['noHeight']+=np.maximum(0,(vapor+direct)-limit)
                    return result
                cycle.air=monitor
                try:
                    r=season(s,g,col,maxdt=dt)
                finally:
                    cycle.air=step
            else:
                r=season(s,g,col,maxdt=dt)
            assert r.pop('steps')==n and r.pop('dt')==dt
            waterError=r.pop('maxError')/inventory
            residual=s.check(inventory)/inventory
            vaporError=float((s.vapor-q+r['precip']-r['evap']).sum()/N)
            assert abs(vaporError)<1e-9
            r['demand']=col.potential*(col.t>=ZERO)*DAY*90
            # End-of-season liquid exposed on warm tiles, not a new reservoir.
            liquid=(s.liquid+s.land)*(col.t>=ZERO)
            if mode=='replay' and year==2:
                film=s.land*(col.t>=ZERO)
                open_water=s.liquid*(col.t>=ZERO)
                assert np.array_equal(film+open_water,liquid)
                exposure.append(dict(season=k,filmPerGridArea=float(film.mean()),
                    openPerGridArea=float(open_water.mean()),filmHash=digest(film),
                    openHash=digest(open_water)))
            history.append(dict(year=year+1,k=k,start=initial,end=s.signature(),waterError=waterError,
                residual=residual,vaporError=vaporError,accessible=float(liquid.mean()),
                endStocks={k:x/N for k,x in s.stocks().items()},
                flux={t:float(x.mean()) for t,x in r.items()}))
            for t,x in r.items():
                sums[t]=sums.get(t,0)+x
            maps[f'snow{year}_{k}']=s.snow.copy()
            if year==2:
                maps[f'liquid{k}']=liquid
                maps[f'melt{k}']=r['melt']
    p=sums['precip']
    ratio,valid=cold(p,sums['demand'])
    rh=sums['rh']/4
    assert np.array_equal(valid,o['demand']>0)
    assert np.isfinite(rh).all() and rh.min()>=0 and rh.max()<=1+1e-12
    maps.update(sums,rh=rh,valid=valid,ratio=ratio)
    maps['snow']=s.snow
    # Only cells within the defined domain are treated. Both L fields remain
    # untouched outside it. Physical observations are kept separately above.
    fieldsOut=dict(wet=np.where(valid,ratio.round(6),values('wetnessField')),
                   rh=np.where(valid,rh.round(6),values('humidityTransportField')))
    sha=lambda a:sha256(a.astype('<f8').tobytes()).hexdigest()
    row=dict(info=info,meta=meta,steps=n,dt=dt,initial=old['initial'],
             air=dict(kgPerM2=float(a.mean()),minimum=float(a.min()),maximum=float(a.max()),
                hash=digest(a),relativeStep=err,relativeBound=bound,globalStep=float((b-a).sum()/N)),
             old=stats(o['precip']),annual=stats(p),history=history,
             undefined=int((~valid).sum()),zeroDemandWithP=int(((~valid)&(p>0)).sum()),
             coldSnow=float(s.snow[~valid].mean()),landUndefined=int(((z>0)&~valid).sum()),
             signature=digest(a,p,rh,valid,s.snow,s.stream,sums['melt'],sums['demand']),
             jsonFields={k:sha(x) for k,x in fieldsOut.items()})
    if mode in ('half','seam'):
        ref=np.load(out/'wall'/f'{seed}.npz')['precip']
        row['relativeL1']=float(abs(ref-p).sum()/ref.sum())
    dest=out/mode
    dest.mkdir(exist_ok=True)
    (dest/f'{seed}.json').write_text(json.dumps(row,indent=1,allow_nan=False)+'\n')
    if mode=='replay':
        assert np.allclose(p,diagnostic['fixed']+diagnostic['shift'],rtol=1e-12,atol=1e-10)
        top=np.argsort(p.ravel())[-328:]
        receipt={key:dict(mean=float(x.mean()),top328Mean=float(x.ravel()[top].mean()),sha=sha(x))
                 for key,x in diagnostic.items()}
        (dest/f'{seed}-exposure.json').write_text(json.dumps(exposure,indent=1)+'\n')
        (dest/f'{seed}-receiver.json').write_text(json.dumps(receipt,indent=1)+'\n')
    if mode=='wall':
        payload=dict(info=info,signature=row['signature'],valid=valid.ravel().tolist(),
                     **{k:x.ravel().tolist() for k,x in fieldsOut.items()})
        (dest/f'{seed}-fields.json').write_text(json.dumps(payload,allow_nan=False))
    if mode!='half':
        np.savez_compressed(dest/f'{seed}.npz',**maps)
    print(seed,mode,round(time.monotonic()-start,2),n,err,row['annual'],flush=True)


if __name__=='__main__':
    for i in sys.argv[4:]:
        run(Path(sys.argv[1]),Path(sys.argv[2]),int(i),sys.argv[3])
