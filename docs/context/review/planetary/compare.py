"""Conservation, frozen controls, handoff and conditional admission. No seed search."""
from pathlib import Path
import numpy as np
import sys,json
from sphere import Planet,N
from pin import PAIRS,digest,KM

HERE=Path(__file__).resolve().parent


def read(f):
    return json.loads(f.read_bytes())


def distance(before,after):
    return float(abs(after-before).sum()/before.sum())


def boundary(p,d,seed,z):
    # Newly identified neighbors can expose a cut through the legacy substrate.
    source=read(d/'causal-slip'/(seed+'-field.json'))
    owners=np.array(source['owners'])
    q=np.array(source['q'])
    assert np.array_equal(q,read(d/'causal-slip/i'/(seed+'-maps.json'))['q'])
    i,j=p.i,p.j
    def measure(mask):
        a,b=i[mask],j[mask]
        step=abs(z[a]-z[b])*KM
        contrast=abs(q[a]-q[b])
        jump=int(np.argmax(step))
        return dict(faces=int(mask.sum()),plateChanges=int((owners[a]!=owners[b]).sum()),
            meanJumpKm=float(np.mean(step)),maxKm=float(step[jump]),maxPair=[int(a[jump]),int(b[jump])],
            meanCrustContrast=float(np.mean(contrast)),lengthKm=float(p.length[mask].sum()/1000))
    new=(abs(i%256-j%256)+abs(i//256-j//256))>1
    return dict(joined=measure(new),old=measure(~new))


def summarize(p,d,t,i):
    w=PAIRS[i]['integrated']
    seed=str(w['seed'])
    previous=read(HERE.parent/'vertical-exchange/evidence/wall'/(seed+'.json'))
    old=read(d/'causal-slip/i'/(seed+'-result.json'))
    assert old['status']==w['status'] and old['imported']==w['imported']
    assert read(d/'causal-slip/i'/(seed+'-evidence.json'))==w['evidence']
    original=np.load(t/'original'/(seed+'.npz'))['precip']
    assert digest(original)==previous['rainHash']
    admission=read(t/'bindings'/(seed+'-admission.json'))
    assert admission['seed']==int(seed) and admission['strictExport'] is None
    assert admission['mesh']==p.hash and admission['terrain']==w['final']['signed']
    def data(mode):
        with np.load(t/mode/(seed+'.npz')) as file:
            return dict(file)
    controls=data('planet')
    log=read(t/'planet'/(seed+'.json'))
    out=dict(seed=int(seed),statusL=old['status'],geographyM=admission['eligible'],
             reasons=admission['reasons'],strictM='not_run',rectangular=previous['stats'],
             inheritedEdges=boundary(p,d,seed,controls['z']))
    rain={}
    for mode in ('fast','planet','half','repeat'):
        v=data(mode) if mode!='planet' else controls
        r=read(t/mode/(seed+'.json'))
        assert r['mode']==('planet' if mode=='repeat' else mode)
        assert r['W']==PAIRS[i]['slip']['stock']==previous['source']['W']
        assert r['initialKgM2']==previous['source']['kgPerM2']
        assert r['flow']['relativeError']<1e-10 and r['flow']['maxCFL']<=1
        assert r['initial']==log['initial']
        identity=json.loads(str(v['identity']))
        assert identity==r['identity']
        for k in ('version','seed','source','terrain','mesh','flux','streams','year','days'):
            assert identity[k]==log['identity'][k]
        assert identity['steps']==log['identity']['steps']*(2 if mode=='half' else 1)
        for k in ('neighbors','z','down','temperature','wetFraction','demand'):
            assert np.array_equal(v[k],controls[k]),k
        if mode=='repeat':
            assert log==r and controls.keys()==v.keys()
            assert all(np.array_equal(v[k],controls[k]) for k in v)
            out['exactReplay']=True
            continue
        seasons=r['seasons']
        assert len(seasons)==12 and identity['end']==seasons[-1]['end']
        assert identity['start']==seasons[8]['start']
        assert all(x['end']==y['start'] for x,y in zip(seasons,seasons[1:]))
        for s in seasons:
            assert len(s['stocks'])==8 and min(s['stocks'].values())>=0
            assert np.isclose(sum(s['stocks'].values()),r['initialKgM2'],rtol=1e-9,atol=0.)
            assert abs(s['residual'])<1e-9 and s['worst']<1e-9
            assert max(map(abs,s['balances'].values()))<1e-8
        rain[mode]=(v['rain']+v['snowfall']).sum(axis=0)
        assert np.isclose(rain[mode].mean(),r['years'][-1]['mean'])
        snow=np.array([s['stocks']['snow'] for s in seasons[3::4]])
        frigid=(v['temperature']<273.15).all(axis=0)
        assert not v['melt'][:,frigid].any() and not v['film'][:,frigid].any()
        assert not v['open'][:,frigid].any()
        out[mode]=dict(peak=r['years'][-1]['peak'],top328=r['years'][-1]['top328'],
                mean=r['years'][-1]['mean'],annualEndSnow=snow.tolist(),
                annualNetSnow=np.diff(np.r_[0,snow]).tolist(),
                coldFraction=float(frigid.mean()),snowInColdFraction=float(v['snow'][-1,frigid].sum()/v['snow'][-1].sum()),
                endSnowPeak=float(v['snow'][-1].max()),filmPeak=float(v['film'][-1].max()),
                maximumRelative=max(max(abs(s['residual']),s['worst']) for s in seasons),
                maximumExchangeError=max(abs(e) for s in seasons for e in s['balances'].values()),
                year3={k:sum(s['means'][k] for s in seasons[-4:]) for k in
                       ('condensation','conversion','precip','rain','snowfall','melt','evap','returned')})
    out['relativeL1']=dict(geometry=distance(original.ravel(),rain['fast']),
        physics=distance(rain['fast'],rain['planet']),half=distance(rain['planet'],rain['half']))
    fast,full=[read(t/'bindings'/(seed+'-'+m+'.json')) for m in ['fast','planet']]
    assert full['checkpoint']['identity']==log['identity']
    assert fast['visits']==full['visits']
    for k in ('water','land','basins'):
        assert full[k]['records']==fast[k]['records']
        assert full[k]['largest']['membership']==fast[k]['largest']['membership']
    out['consumers']=dict(visits=full['visits'],waterZones=full['water']['records'],
        regionalReturnError=abs(full['regional']['rainOverlapErrorKg'])/full['regional']['annualRainKg'],
        returnedKg={name:sum(row['returnedKg'] for row in b['hydrology']) for name,b in [('fast',fast),('planet',full)]},
        changed=[k for k in ('land','water','basins') if full[k]['digest']!=fast[k]['digest']])
    return out


if __name__=='__main__':
    p=Planet()
    d,t=map(Path,sys.argv[1:3])
    print(json.dumps([summarize(p,d,t,int(i)) for i in sys.argv[3:]],indent=1,allow_nan=False))
