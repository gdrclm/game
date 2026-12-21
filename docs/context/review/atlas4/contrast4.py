"""Always compare annual effects on the same addresses. No game calibration."""
from pathlib import Path
import sys
import json
import numpy as np
from settings import HERE, ROOTS, HOLDOUT
from proof4 import read, unpack, load, fingerprint, Planet, N, emit
from pin import KM, DAY, digest
from basin import KGM
from contrast import describe


def compare(p,y,x,seed):
    a=read(y/'joint'/f'{seed}-proof.json')
    m,f,o=load(p,y,seed,pinned=a['identity'])
    belt=(abs(p.lat)<np.pi/12)&(f['z']<=0)
    precip=o['precip'][8:].sum(0)
    dry=(f['z']>0)&(o['wetFraction'][-1]==0)
    snow=o['snow'][3::4]
    summary=dict(seed=seed,identity=a['identity'],physicalReplay=a['replay'],maxError=a['worst'],
        maxChannelError=a['absChannel'],clock=a['clock'],gridMax=m['flow']['maxCFL'],
        years=m['years'],almostDry=float(np.mean(precip[belt]<1e-9)) if belt.any() else None,
        zonalRain=[float(precip[b].mean()) if b.any() else None
                   for b in [belt & (abs(p.lat)*180/np.pi>=j)&(abs(p.lat)*180/np.pi<j+3)
                             for j in range(0,15,3)]],
        landSnowGrowing=int(np.count_nonzero(dry&(snow[0]<snow[1])&(snow[1]<snow[2]))),
        landSnowSeasonal=int(np.sum(dry&(np.min(o['snow'][8:],axis=0)==0)&(snow[2]+o['melt'][8:].sum(0)>0))),
        neverThaw=int(np.sum(dry&(o['temperature'].max(0)<273.15)&(snow[2]>0))),
        repeatAmplitude=float(np.mean(abs(o['precip'][8:]-o['precip'][4:8]))),
        convectionShare=float(o['convective'][8:].sum()/o['condensation'][8:].sum()),
        hydro=dict(oceanReturnKg=sum(r['basins']['oceanReturnKg'] for r in m['seasons'][8:]),
                   cascadeKg=sum(r['basins']['internalTransfersKg'] for r in m['seasons'][8:]),
                   final=m['seasons'][-1]['basins']))
    if seed in ROOTS:
        hist=read(x/'joint'/f'{seed}.json')
        assert hist==read(HERE.parent/'atlas3/evidence'/f'{seed}.json')
        old=unpack(x/'joint'/f'{seed}.npz')
        previous=describe(p,old,hist)
        assert hist['identity']['streams']==m['streams'] and hist['W']==m['W']['equivalentDepth']
        assert hist['geology']['source']==m['geology']['source']
        assert np.array_equal(old['z']>0,f['z']>0)
        assert .231<=previous['dryFraction']<=.353 and np.all(np.diff(previous['meanSnow'])>0)
        rain=(old['rain']+old['snowfall']).sum(0)
        summary.update(previous=previous,oldVsNew=dict(
            changeRelativeL1=float(np.sum(abs(precip-rain))/rain.sum()),
            seaWetGain=int(np.sum(belt&(rain<1e-9)&(precip>=1e-9))),
            seaWetLoss=int(np.sum(belt&(rain>=1e-9)&(precip<1e-9))),
            tropicalMeanChange=float((precip-rain)[belt].mean()),
            dryParentChange=int(np.sum(old['wetFraction'][-1]!=o['wetFraction'][-1])),
            runoffL1=float(np.abs(o['runoff'][8:]-old['runoff']).mean()),
            snowChange=float(np.mean(snow[2]-old['snow'][-1]))))
    return summary


def control(p,y,x):
    seed=ROOTS[0]
    m,f,o=load(p,y,seed)
    old=unpack(x/'joint'/f'{seed}.npz')
    h=read(x/'joint'/f'{seed}.json')
    metrics=('precip','snow','melt','sublimation','evap','runoff','convective','saturation')
    variants={'joint':o}
    manifests={'joint':m}
    for mode in ('old','geometry','climate','noSnowExchange','oneLevel','half','twoKm','off'):
        a=read(y/mode/f'{seed}.json')
        trial=unpack(y/mode/f'{seed}-trial.npz')
        assert a['mode']==mode and a['seed']==seed and len(a['years'])==3 and len(a['seasons'])==12
        assert all(m[key]==a[key] for key in ('version','seed','W','streams','mesh','profile','area','heatAccumulator'))
        z=old['z'] if mode in ('old','climate') else f['z']
        assert np.array_equal(trial['z'],z) and digest(z)==a['support']
        assert (a['levels']=={'old':[3],'geometry':[3],'off':[],'oneLevel':[3],
                             'twoKm':[2]}.get(mode,[1,2,3,4]))
        assert a['snowExchange']==(mode not in ('old','geometry','noSnowExchange'))
        assert a['steps']==m['steps']*(2 if mode=='half' else 1)
        assert a['flow']['maxCFL']<=1
        for k,r in enumerate(a['seasons']):
            assert len(r['stocks'])==9 and abs(sum(r['stocks'].values())/(a['W']['equivalentDepth']*KGM)-1)<1e-9
            assert not k or r['start']==a['seasons'][k-1]['end']
            assert r['worst']<=1e-9 and abs(r['residual'])<=1e-9
            assert max(map(abs,r['balances'].values()))<=1e-8
            for key in metrics:
                assert r['means'][key]==trial[key][k].mean()
        assert all(v.shape==(12,N) and np.isfinite(v).all() for k,v in trial.items() if k!='z')
        assert all(digest(v.reshape(128,256))==a['years'][k]['hash']
                   for k,v in enumerate(trial['precip'].reshape(3,4,N).sum(1)))
        if mode=='old':
            for key in metrics:
                expected=(old['rain']+old['snowfall'] if key=='precip' else
                          (np.zeros((4,N)) if key=='sublimation' else old[key]))
                assert np.allclose(trial[key][8:],expected,rtol=1e-12,atol=1e-9),key
            assert all(abs(q['mean']-r['mean'])<1e-9 for q,r in zip(a['years'],h['years'],strict=True))
        if mode=='off':
            assert not np.any(trial['convective'])
        variants[mode]=trial
        manifests[mode]=a
    effects={}
    for key in metrics:
        annual={k:v[key][-1] if key=='snow' else
                    (v[key][8:].mean(0) if key=='saturation' else v[key][8:].sum(0))
                for k,v in variants.items()}
        def row(delta):
            return dict(mean=float(delta.mean()),L1=float(abs(delta).mean()),max=float(abs(delta).max()))
        base=annual['old']
        terrain=annual['geometry']-base
        physics=annual['climate']-base
        both=annual['joint']-base
        effects[key]=dict(geography=row(terrain),exchange=row(physics),joint=row(both),
                         interaction=row(both-terrain-physics),
                         ablated={k:row(v-annual['joint']) for k,v in annual.items() if k not in
                                  ('joint','old','climate','geometry')})
    return dict(seed=seed,relativeTo='Atlas-3 for factorial, Atlas-4 for ablations',
                years={k:a['years'][-1] for k,a in manifests.items()},
                manifests={k:fingerprint(a) for k,a in manifests.items()},effects=effects)


if __name__=='__main__':
    y,x=map(Path,sys.argv[1:3])
    p=Planet()
    if sys.argv[3:]==['cross']:
        result=control(p,y,x)
    else:
        result=[compare(p,y,x,int(seed)) for seed in sys.argv[3:]]
    print(json.dumps(result,allow_nan=False,indent=1))
