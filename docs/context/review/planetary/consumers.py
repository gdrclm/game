"""Publish deterministic full-area planetary measurements; no strict game output."""
from pathlib import Path
import hashlib,json,subprocess,sys
import numpy as np

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/'vertical-exchange'))
from sphere import Planet,digest as rasterhash

LAB='worldgen-v1-06a2m-atlas-1'
VERSION='06a2m.physical-climate.atlas-1'
N=32768
schema=json.loads(subprocess.check_output(['node','-e',
    'process.stdout.write(JSON.stringify(require(process.argv[1]).series))',
    str(HERE.parent/'vertical-exchange/interface.cjs')]))


def wire(obj):
    return json.dumps(obj,separators=(',',':'),allow_nan=False).encode()


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def read(path):
    return json.loads(path.read_bytes())


def project(root,world,samples,area,z):
    # The L fine dual cells straddle some macro borders. Retain all nonzero
    # intersection weights, even where an offshore center meets a dry patch.
    folder=root/'i'
    seed=str(world['seed'])
    reg=world['regional']
    g=reg['grid']
    assert g['subdivision']==8
    for ext,key in (('.bin','hash'),('.f32','signed')):
        assert digest((folder/(seed+ext)).read_bytes())==reg[key]
    weights=np.fromfile(folder/(seed+'.bin'),'<f8').reshape(-1,5)[:,0]
    fine=np.fromfile(folder/(seed+'.f32'),'<f4')
    assert len(fine)==g['width']*g['height'] and len(weights)==N+len(fine)
    yy,xx=np.divmod(np.arange(len(fine)),g['width'])
    def spread(k,o):
        c=o+(k+4)//8
        w=((k%8)==4)*.5
        return [(c,1-w),(c-1,w)]
    overlap=np.zeros(N)
    land=np.zeros(N)
    rain=np.zeros(len(fine))
    support=np.zeros(len(fine))
    for x,k in spread(xx,g['originX']):
        for y,l in spread(yy,g['originY']):
            w=k*l
            ids=w>0
            idx=(x+256*y)[ids]
            assert ((idx>=0)&(idx<N)).all()
            a=weights[N:][ids]*w[ids]
            overlap+=np.bincount(idx,weights=a,minlength=N)
            land+=np.bincount(idx,weights=a*(fine[ids]>0),minlength=N)
            rain[ids]+=w[ids]*samples['rain'][:,idx].sum(axis=0)
            support[ids]+=w[ids]
    assert np.all(support==1) and np.all(overlap+weights[:N]==1)
    dry=land+weights[:N]*(z>0)
    assert np.all(1-dry==samples['wetFraction'])
    fineTotal=float(rain@weights[N:])
    macroTotal=float(samples['rain'].sum(axis=0)@overlap)
    assert abs(fineTotal-macroTotal)<1e-10*max(1,macroTotal)
    # An area-integrated film is already diluted to the full cell. Allocate
    # only to land overlap; never add ocean water to film.
    fraction=np.divide(land,dry,out=np.zeros_like(land),where=dry>0)
    return dict(regionalSource=reg['hash'],signed=reg['signed'],areaM2=float(overlap.sum()*area),
                fineLandM2=float(land.sum()*area),annualRainKg=fineTotal*area,
                rainOverlapErrorKg=(fineTotal-macroTotal)*area,
                endFilmKg=(samples['film']@fraction*area).tolist(),
                fineRainHash=digest(rain.astype('<f8').tobytes()))


def build(path,root):
    log=read(path.with_suffix('.json'))
    with np.load(path,allow_pickle=False) as p:
        assert rasterhash(*[p[key] for key in ('saturation','snow','film','open','wetFraction','temperature',
                            'rain','snowfall','melt','runoff','demand','evap','snowDays')])==log['observationHash']
        seed=int(p['seed'])
        identity=json.loads(str(p['identity'].item()))
        area=float(p['area'])
        z=p['z'].reshape(N)
        down=p['down'].reshape(N)
        edges=p['neighbors'].reshape(N,4)
        temp=p['temperature'].reshape(4,N)
        sample={k:p[k].reshape(4,N) for k in schema}
    assert identity['seed']==seed and identity['version']==LAB
    assert identity==log['identity'] and identity['flux']==log['flow']['flux']
    planet=Planet()
    assert identity['mesh']==planet.hash and np.array_equal(edges,planet.neighbors)
    dest,time=planet.drainage(z)
    assert np.array_equal(dest.ravel(),down) and rasterhash(dest,time)==log['flow']['drainage']
    old=read(HERE.parent/'vertical-exchange/evidence/wall'/f'{seed}.json')['source']
    pairs=read(HERE.parent/'procedural/results.json')['pairs']
    w=next(x['integrated'] for x in pairs if x['integrated']['seed']==seed)
    assert identity['terrain']==w['final']['signed']==old['final']
    assert identity['source']==old['source'] and identity['streams']==w['streams']
    assert np.array_equal(z,read(root/'i'/f'{seed}-maps.json')['final'])
    assert abs(area/old['dx']**2-1)<1e-12
    reg=project(root,w,sample,area,z)
    return dict(version=VERSION,identity=identity,areaM2=area,areaBasis='total_cell',
                schema=schema,regional=reg,neighbors=edges.tolist(),z=z.tolist(),
                down=down.tolist(),temperatureK=temp.tolist(),
                seasons=[dict(index=s,data={k:v[s].tolist() for k,v in sample.items()}) for s in range(4)])


if __name__=='__main__':
    data=build(*map(Path,sys.argv[1:]))
    raw=wire(data)
    # Independent byte receipt crosses the process boundary. Compare the
    # resulting receipt to the committed one on replay.
    result=subprocess.check_output(['node',str(HERE/'consumers.cjs'),digest(raw)],input=raw)
    receipt=json.loads(result)
    assert receipt['checkpoint']['sha256']==digest(raw)
    log=read(Path(sys.argv[1]).with_suffix('.json'))
    for measurement,season in zip(receipt['hydrology'],log['seasons'][-4:]):
        if measurement['returnedKg'] is None:
            assert season['means']['returned']==0
        else:
            assert np.isclose(measurement['returnedKg']/(N*data['areaM2']),
                              season['means']['returned'],atol=1e-10,rtol=1e-11)
    sys.stdout.buffer.write(result)
