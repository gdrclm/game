"""Read-only coupling from a completed L surface into a bounded water inventory."""
from pathlib import Path
from functools import cache
import numpy as np
from hashlib import sha256
import json,sys,time
from cycle import Terrain,State,season
from thermo import Column,DAY,ZERO
from transport import Flow,digest

HOME=Path(__file__).parent
EARTH=json.loads((HOME.parent/'earth/ledger.json').read_text())
KM=EARTH['analogues']['volumeMean']['kmPerV']
N=32768
DX=1000*np.sqrt(4*np.pi*EARTH['radiusKm']**2/N)
KGM=KM*1000*1020
SHAPE=(128,256)


# Historic controls are opened only by their explicit readers.
@cache
def _archive(name):
    if name == 'PAIRS':
        return json.loads((HOME.parent/'procedural/results.json').read_text())['pairs']
    raise AttributeError(name)


__getattr__ = _archive


def allocate(folder,w,z):
    """Split fine dual cells exactly over the macro areas straddling a boundary."""
    b=folder/f"{w['seed']}.bin"
    fine=folder/f"{w['seed']}.f32"
    info=w['regional']
    for path,k in [(b,'hash'),(fine,'signed')]:
        assert sha256(path.read_bytes()).hexdigest()==info[k]
    area=np.fromfile(b,'<f8').reshape(-1,5)[:,0]
    depth=np.fromfile(fine,'<f4').astype(float)
    g=info['grid']
    assert len(depth)==g['width']*g['height'] and g['subdivision']==8
    yy,xx=np.divmod(np.arange(len(depth)),g['width'])
    def spread(k,origin):
        # Centers exactly halfway between macro centers split their weight.
        base=origin+(k+4)//8
        split=((k%8)==4)*.5
        return [(base,1-split),(base-1,split)]
    wet=area[:N]*(z.ravel()<=0)
    water=area[:N]*np.maximum(0,-z.ravel())
    cover=area[:N].copy()
    for x,k in spread(xx,g['originX']):
        for y,l in spread(yy,g['originY']):
            weight=area[N:]*k*l
            use=weight>0
            idx=(x+256*y)[use]
            def add(measure):
                return np.bincount(idx,weights=measure[use],minlength=N)
            cover+=add(weight)
            wet+=add(weight*(depth<=0))
            water+=add(weight*np.maximum(0,-depth))
    assert np.all(cover==1)
    return wet.reshape(SHAPE),water.reshape(SHAPE)


def model(src,index):
    PAIRS = _archive('PAIRS')
    pair=PAIRS[index]
    w=pair['integrated']
    seed=w['seed']
    folder=src/'i'
    def read(name):
        return json.loads((folder/f'{seed}-{name}.json').read_bytes())
    original=read('result')
    assert all(original[k]==w[k] for k in ('regional','final','status','imported'))
    assert read('evidence')==w['evidence']
    natural=read('natural')
    assert natural['streams']==w['streams'] and natural['axes']==w['axes']
    def raster(v):
        return np.asarray(v).reshape(SHAPE)
    z=raster(read('maps')['final'])
    wet,depth=allocate(folder,w,z)
    W=pair['slip']['stock']
    error=float(depth.mean()-W)
    assert abs(error-w['regional']['serializedWaterError'])<1e-11
    # Undo ONLY the documented float32 water-volume residue, once at intake.
    initial=depth*(W/depth.mean())*KGM
    fields=natural['fields']
    wind=fields['prevailingWindField']
    speed=5*raster(wind['magnitudeValues'])
    u,v=[raster(wind[k+'Values']) for k in ('x','y')]
    norm=np.hypot(u,v)
    flow=Flow.centered(speed*u/norm,speed*v/norm,DX)
    down=raster(natural['drainage']['downstreamCellIndices'])
    grid=Terrain(flow,wet,z,down)
    thermal=raster(fields['latitudeBandBaselineField']['values'])
    northern=np.arange(SHAPE[0])[:,None]<=thermal[:,0].argmax()
    profiles=[]
    for p in (0.,.5,1.,.5):
        profiles.append(Column(np.maximum(0,z)*KM,thermal,np.where(northern,p,1-p),speed))
    metadata=dict(seed=seed,macroSeed=natural['streams']['macroGeographySeed'],W=W,kgPerM2=W*KGM,
        rawResidual=error,dx=DX,initialHash=digest(initial),source=digest(z,wet,thermal,u,v,speed,down),
        final=w['final']['signed'],area=float(wet.sum()),mixed=int(((wet>0)&(wet<1)).sum()))
    return metadata,grid,profiles,State.initial(initial),z,fields


def conditions(z,warmth,wet):
    land=z>0
    return {key:int((land&mask).sum()) for key,mask in {
        'coldWet':(warmth<.28)&(wet>=.52),'coldDry':(warmth<.28)&(wet<.34),
        'warmWet':(warmth>=.76)&(wet>=.52),'warmDry':(warmth>=.76)&(wet<.34),
        'temperate':(warmth>=.46)&(warmth<.62),
        'dry':wet<.34,'wet':wet>=.52}.items()}


def simulate(src,out,index):
    start=time.monotonic()
    info,grid,cols,state,z,fields=model(src,index)
    seed=info['seed']
    total=info['kgPerM2']*N
    history=[]
    snapshots={}
    def mean(x):
        return float(np.mean(x))
    initial=state.signature()
    for year in range(3):
        sums={}
        for i,col in enumerate(cols):
            before=state.signature()
            assert before==(initial if not history else history[-1]['end'])
            r=season(state,grid,col)
            err=state.check(total)
            row=dict(year=year+1,season=i,start=before,end=state.signature(),steps=r.pop('steps'),
                     dt=r.pop('dt'),relativeMax=r.pop('maxError')/total,residual=err/N,
                     stocks={k:v/N for k,v in state.stocks().items()},
                     means={k:mean(a) for k,a in r.items()})
            history.append(row)
            snapshots[f'snow{year}_{i}']=state.snow.copy()
            r['demand']=col.potential*(col.t>=ZERO)*DAY*90
            for key,arr in r.items():
                sums[key]=sums.get(key,0.)+arr
        print(seed,year+1,row['stocks'],err/N,flush=True)
    p=sums['precip']
    rh=sums['rh']/4
    denom=p+sums['demand']
    wet=np.divide(p,denom,out=np.zeros_like(p),where=denom>0)
    for arr in (wet,rh):
        assert np.isfinite(arr).all() and arr.min()>=0 and arr.max()<=1+1e-12
    t=np.array(fields['temperatureColdLoadField']['values']).reshape(SHAPE)
    old=np.array(fields['wetnessField']['values']).reshape(SHAPE)
    # Consumer compatibility rounds just as the climate owner does.
    wet=np.round(wet,6)
    rh=np.round(rh,6)
    row=dict(info=info,jsonFields={k:sha256(v.astype("<f8").tobytes()).hexdigest() for k,v in [("wet",wet),("rh",rh)]},history=history,initial=initial,undefined=int((denom==0).sum()),
        fields=digest(p,sums['evap'],rh,wet,state.snow,state.stream),
        before=conditions(z,t,old),after=conditions(z,t,wet),
        year3={key:dict(mean=mean(arr),land=mean(arr[z>0]),max=float(arr.max())) for key,arr in
               dict(sums,rh=rh,wet=wet,snow=state.snow).items()},
        stockDrift=float(max(abs(x['residual']) for x in history)),
        changed=int(np.count_nonzero(old!=wet)))
    np.savez_compressed(out/f'{seed}.npz',**snapshots,**dict(sums,rh=rh),stock=state.snow,
                        original=old,wet=wet,z=z,t=t,capacity=cols[0].capacity)
    (out/f'{seed}-fields.json').write_text(json.dumps(dict(info=info,wet=wet.ravel().tolist(),
        rh=rh.ravel().tolist(),signature=row['fields']),separators=(',',':'),allow_nan=False))
    (out/f'{seed}.json').write_text(json.dumps(row,indent=1,allow_nan=False)+'\n')
    print(seed,'seconds',time.monotonic()-start,flush=True)


if __name__=='__main__':
    simulate(Path(sys.argv[1]),Path(sys.argv[2]),int(sys.argv[3]))
