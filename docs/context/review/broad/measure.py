"""Reconstruct the physical source ledger. Run after sources.cjs, from repo root."""
from pathlib import Path
from hashlib import sha256
from itertools import permutations, product
from functools import lru_cache
import sys, gzip, json, csv
import numpy as np
from scipy.fft import dctn
from scipy.ndimage import label,distance_transform_edt

out=Path(__file__).parent
sample=json.loads((out.parent/'transmission/sample.json').read_text())
seeds=sample['atlas']+sample['interior']
routes={(r['seed'],r['model']):r for r in json.loads((out/'routes.json').read_text())}
archive={(r['seed'],r['model']):r for r in map(json.loads,gzip.open(out.parent/'transmission/interventions.jsonl.gz'))}
row,col=np.indices((128,256))
freq=np.hypot(row/256,col/512)
scales=(16,32,64)

def rms(x):
    return float(np.mean(x*x)**.5) if x.size else None

def spectrum(x):
    # Wavelength in macro cells. Half-periods on the finite rectangle.
    a=dctn(x,type=2,norm='ortho')/np.sqrt(x.size)
    a[0,0]=0
    assert abs(np.linalg.norm(a)-x.std())<1e-12
    return a

def scale(x):
    a=spectrum(x)
    energy=a*a
    return dict(mean=float(x.mean()),sd=float(x.std()),low=float(x.min()),high=float(x.max()),
        **{'rms'+str(w):float(energy[freq<=1/w].sum()**.5) for w in scales},
        **{'fraction'+str(w):float(energy[freq<=1/w].sum()/energy.sum()) if x.std()>1e-14 else None for w in scales})

def components(mask):
    ids,n=label(mask)
    sizes=np.bincount(ids.ravel())[1:]
    return dict(dry=int(mask.sum()),components=n,largest=int(sizes.max(initial=0)),
                major=sorted(map(int,sizes[sizes>=819]),reverse=True))

def sources(root,seed):
    path=root/str(seed)
    trace=json.loads((path/'trace.json').read_text())
    @lru_cache(None)
    def a(key):
        data=(path/(key+'.bin')).read_bytes()
        assert sha256(data).hexdigest()==trace['arrays'][key]
        return np.frombuffer(data,dtype='<f8').reshape(row.shape)
    return trace,a

def distance(edges):
    dist=np.full(row.shape,np.inf)
    for edge in edges:
        p,q=edge['loadSpan']
        x,y=col-p['x'],row-p['y']
        u,v=q['x']-p['x'],q['y']-p['y']
        t=np.clip((x*u+y*v)/(u*u+v*v),0,1)
        dist=np.minimum(dist,np.hypot(x-u*t,y-v*t))
    return dist

def zones(trace,a):
    direct=np.logical_or.reduce([a(k)>0 for k in ['u','s','f','ridge']])
    d=distance(trace['primary']['edges'])
    # Largest possible direct radius is round(8.32 * 1.85) = 15.
    assert not direct[d>=16].any()
    unchanged=np.logical_and.reduce([a(p+'1-Y')==a(p+'0-Y') for p in ['00','01','10','11']])
    return dict(direct=direct,outside=~direct,beyond16=d>=16,beyond32=d>=32,
                unchangedOutside=(d>=16)&unchanged)

def decompose(a,field):
    # Average signed marginal increments over the six orders of enabling
    # z, the other seeded fields and outgoing contact effects.
    parts={k:np.zeros(row.shape) for k in ['z','other','contacts']}
    for order in permutations(range(3)):
        bits=['0']*3
        before=a('000-'+field)
        for i in order:
            bits[i]='1'
            after=a(''.join(bits)+'-'+field)
            parts[['z','other','contacts'][i]]+=(after-before)/6
            before=after
    parts['intraplate']=a('000-'+field)-a('plane-'+field)
    total=a('111-'+field)-a('plane-'+field)
    assert np.abs(sum(parts.values())-total).max()<1e-13
    parts['total']=total
    coeff={k:spectrum(x) for k,x in parts.items()}
    for w in scales:
        mask=freq<=1/w
        base=coeff['total'][mask]
        assert (base@base)>0
        gains={k:float(base@v[mask]/(base@base)) for k,v in coeff.items()}
        assert abs(sum(gains.values())-2)<1e-11
        yield w,gains

def bound():
    # Bound oscillation max-min, even after 1e-6 field rounding.
    e=1e-6
    c=.04+e
    w=c+e
    h=.08*w+.05*c+e
    d=.26*h+.05*w+.03*c+e
    t=.30*w+.12*c+e
    x=.66*w+.16*h+.08*t+.20*d+e
    assert x < .03 < .2/3
    return dict(C=c,warp=w,mountain=h,basin=d,plateau=t,X=x)

def evaluate(root,seed):
    trace,a=sources(root,seed)
    st=trace['states']
    assert len(st)==23 and st['restore']==st['111']
    W=trace['inventory']['equivalentDepth']
    assert .2/3<=W<=.1
    assert np.ptp(a('plane-Y'))<1e-13
    assert np.ptp(a('bedOnly-Y'))<=bound()['X']
    assert np.array_equal(a('111-M'),a('011-M'))
    assert np.array_equal(a('100-M'),a('000-M'))
    for mode in ('111','110','plane'):
        assert abs(a(mode+'-qEffect').sum())<1e-12
    # Independently interpolate the original bed on the complete interior tiles.
    z=a('z')
    right,bottom=col//16*16,row//16*16
    interior=(right<240)&(bottom<112)
    x,y=right[interior],bottom[interior]
    xw,yw=(col[interior]-x)/16,(row[interior]-y)/16
    rebuilt=sum(z[y+j*16,x+i*16]*(xw if i else 1-xw)*(yw if j else 1-yw)
                for i,j in product(range(2),repeat=2))
    tileError=float(abs(z[interior]-rebuilt).max())
    assert tileError<1e-14
    def nearest(kind):
        return np.minimum.reduce([np.hypot(col-p['seedPoint']['x'],row-p['seedPoint']['y'])
            for p in trace['primary']['plates'] if p['plateClass']==kind])
    dc,do=nearest('continental'),nearest('oceanic')
    q=a('q')
    assert np.max(np.abs(do/(dc+do)-q))<1e-14
    y=a('111-Y')
    quiet=a('110-Y')
    z0=a('111-Z')
    h=st['111']['h']
    h0=st['111']['h0']
    effects=dict(z=z,q=q,background=quiet,full=y,preWater=z0,baseMass=a('111-M'),quietMass=a('110-M'),
        contacts=y-quiet,contactsMass=a('111-M')-a('110-M'),zOn=y-a('011-Y'),
        zQuiet=quiet-a('010-Y'),other=y-a('101-Y'),qOn=a('111-qEffect'),qQuiet=a('110-qEffect'),
        siteBasin=quiet-a('background-Y'),volcanic=z0-y,bedAlone=a('bedOnly-Y'))
    for id in st:
        if id.startswith('minus-'): effects[id]=y-a(id+'-Y')
    regions={}
    for name,mask in zones(trace,a).items():
        if not mask.any():
            regions[name]=dict(cells=0)
            continue
        regions[name]=dict(cells=int(mask.sum()),continental=int((q[mask]>.5).sum()),
            abovePre=int((y[mask]>h0).sum()),abovePost=int((z0[mask]>h).sum()),
            maxPre=float(y[mask].max()-h0),meanPre=float(y[mask].mean()-h0),
            maxQuiet=float(quiet[mask].max()-st['110']['h0']),
            quietAtFullDatum=int((quiet[mask]>h0).sum()),
            rms={k:rms(effects[k][mask]) for k in ['contacts','zOn','qOn','other','volcanic']})
    for key,s in st.items():
        yy,zz=[a(key+'-'+f) for f in ('Y','Z')]
        for v,level in [(yy,s['h0']),(zz,s['h'])]:
            assert abs(np.maximum(0,level-v).mean()-W)<1e-12
        s.update(pre=components(yy>s['h0']),post=components(zz>s['h']),
                 headroom=float(yy.max()-s['h0']),heightAboveMean=float(yy.max()-yy.mean()),
                 Ymean=float(yy.mean()),Ysd=float(yy.std()),Ymin=float(yy.min()),Ymax=float(yy.max()))
    assert np.array_equal(a('transmission-direct')>0,zones(trace,a)['direct'])
    history={}
    paired={}
    for mode,key in [('default','default'),('mainland','mainland'),('transmission','111')]:
        u=a(key+'-Y')
        v=a(key+'-Z')
        dh=st[key]['h0']
        outside=a(mode+'-direct')==0
        local=~outside
        raised=outside&(u>dh)
        paired[mode]=dict(maxDistanceDryOutside=float(distance_transform_edt(outside)[raised].max(initial=0)),
            minimumEffectDryOutside=float((u-quiet)[raised].min()) if raised.any() else None,spectrum=scale(u),mass=scale(a(key+'-M')),effect=scale(u-quiet),
            outside=int(outside.sum()),outsideDry=int((u[outside]>dh).sum()),
            outsideDryAfter=int((v[outside]>st[key]['h']).sum()),
            outsideHead=float(u[outside].max()-dh),
            outsideEffect=rms((u-quiet)[outside]),directEffect=rms((u-quiet)[local]),
            quietDryAtFullLevel=int((quiet>dh).sum()))
    assert np.array_equal(a('110-Y'),a('defaultQuiet-Y'))
    assert np.array_equal(a('110-Y'),a('mainlandQuiet-Y'))
    for mode in ['default','mainland','transmission']:
        r=archive[seed,mode]
        lane=routes[seed,mode]
        assert lane['routeHash']==r['hashes']['routes'] and lane['surfaceHash']==r['hashes']['final']
        assert lane['exact']==lane['seaLanes']
        history[mode]=dict(routes=lane,strict=r['strict'],eligible=r['eligible'],phase2=r['phase2'],
            reason=r['reason'],admission=r['admission'],shape=r['shape'])
    return dict(**trace,scales={k:scale(v) for k,v in effects.items()},zones=regions,
        attribution={field:dict(decompose(a,field)) for field in ['M','Y']},
        archivedFinal=history,tileError=tileError,paired=paired)

if __name__=='__main__':
    root=Path(sys.argv[1])
    results=[evaluate(root,s) for s in seeds]
    (out/'sources.json').write_text(json.dumps(dict(program='bc2e718',bound=bound(),worlds=results),
        ensure_ascii=False,allow_nan=False,indent=1)+'\n')
    with (out/'worlds.csv').open('w',newline='') as f:
        writer=csv.writer(f,lineterminator='\n')
        writer.writerow(['seed','W','quietMean','quietMax','quietDatum','quietDry','quietLargestAfterVolcanism',
            'activeDry','activeLargest','outside','dryOutside','beyond16','dryBeyond16','contactProjection64','qSD','zSD'])
        for r in results:
            quiet,full=[r['states'][i] for i in ['110','111']]
            writer.writerow([r['seed'],r['inventory']['equivalentDepth'],quiet['Ymean'],quiet['Ymax'],quiet['h0'],
                quiet['pre']['dry'],quiet['post']['largest'],full['pre']['dry'],full['pre']['largest'],
                *(r['zones'][k][v] for k in ['outside','beyond16'] for v in ['cells','abovePre']),
                r['attribution']['Y'][64]['contacts'],*(r['scales'][k]['sd'] for k in ['qOn','zOn'])])
