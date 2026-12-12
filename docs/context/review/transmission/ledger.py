"""python ledger.py RAW · reconcile limited strict replays and numerical interventions."""
import csv
import gzip
from hashlib import sha256
import json
from pathlib import Path
import sys
import numpy as np
from scipy.ndimage import convolve1d,label

out=Path(__file__).parent
sys.path.insert(0,str(out.parent/'mainland'))
from forms import describe,measure

raw=Path(sys.argv[1])
samples=json.loads((out/'sample.json').read_text())
seeds=sum(samples.values(),[])
models=['default','mainland','transmission']
def readlines(name):
    return [json.loads(line) for line in (raw/(name+'.jsonl')).read_text().splitlines()]

def array(seed,model,key):
    return np.fromfile(raw/'raw'/f'{model}-{seed}'/(key+'.bin'),dtype='<f8').reshape(128,256)

def final(seed,model):
    return np.array(json.loads((raw/model/f'{seed}.json').read_text())['fields']['signed']).reshape(128,256)

def rms(x):
    return float(np.sqrt(np.mean(x*x)))

def corr(a,b):
    if not a.std() or not b.std(): return None
    return float(np.corrcoef(a.ravel(),b.ravel())[0,1])

def smooth(a,n):
    for _ in range(n):
        for axis in (0,1):
            a=convolve1d(a,np.array([1,2,3,2,1])/9,axis=axis,mode='nearest')
    return a

def big(mask):
    ids,_=label(mask)
    sizes=np.bincount(ids.ravel())
    return sorted(map(int,sizes[1:][sizes[1:]>=819]),reverse=True)

def evidence(seed,model,r):
    trace=json.loads((raw/'raw'/f'{model}-{seed}'/'trace.json').read_text())
    entries=trace['entries']
    obs=r['observation']
    inventory=obs['water']['inventory']
    assert trace['macroSeed']==r['admission']['macroSeed']
    for k,h in entries[0]['hashFields'].items():
        if k in obs['morphology']['sourceHashes']:
            assert h==obs['morphology']['sourceHashes'][k], (seed,model,k)
    def x(key): return array(seed,model,key)
    u,s,f,a,v,p,l,m,e,w,h,b,t=map(x,['uplift','subsidence','fracture','arc','unload','pressure','plain',
        'mass','composite','warp','mountain','basin','plateau'])
    z=x('initial')
    load=x('load')
    unit=x('unit')
    ridge=load if model=='transmission' else unit
    clip=lambda q:np.clip(q,0,1)
    rawD=clip(.66*w+.16*h+.08*t+.07*m+.03*l-.2*b+.03*x('biasFinal'))
    rawM=clip(.21+.34*p+.22*u-.31*s-.16*f+.07*ridge+.16*l+.06*x('biasMass'))
    rawE=clip(-.01+.53*m+.17*p+.17*u+.08*ridge+.08*l-.11*f-.17*s+.04*(z+.5))
    pressure=clip(.44*u+.14*f+.16*ridge+.18*a-.18*s-.14*v)
    def residual(x):return float(np.max(np.abs(x)))
    Y=x('responded')
    errors=dict(pressure=residual(pressure-p),mass=residual(smooth(rawM,3)-m),
        composite=residual(.78*smooth(rawE,2)+.22*rawE-e),deformed=residual(rawD-x('deformed')),
        blend=residual(.74*smooth(rawD,1)+.26*rawD-x('inheritedBlend')),
        materialSum=abs(float(np.sum(Y-x('inheritedBlend')))),
        preMarine=residual(Y+x('volcanic')-inventory['cutoff']-x('preMarine')))
    assert max(errors.values())<1.6e-6,(seed,model,errors)
    assert np.all((unit>0)==(load>0))
    assert np.all(z<0)
    pre=x('preMarine')
    signed=final(seed,model)
    shape=describe(signed>0)
    adm=r['admission']
    assert [b['area'] for b in shape['bodies']]==sorted([c['landCells'] for c in adm['continents']],reverse=True)
    assert r['status'] in ['accepted','geographic','retryable_gameplay']
    if r['exported']:
        assert r['phase2Data']['causalSourceReplay']=='pass'
        assert len(r['packages'])==3 and adm['mountains'] and adm['passages']
    else:
        assert r['decision']['verified']
    active=load>0
    dY=Y-x('bed-bed')
    amount=float((dY*(z+.5)).sum()/((z+.5)**2).sum())
    local=[]
    for body,mask in measure(signed>0):
        local.append(dict(anchor=body['anchor'],border=body['border'],area=body['area'],
            bedRMS=rms(dY[mask]),ridgeRMS=rms((Y-x('R-bed'))[mask]),upliftRMS=rms((Y-x('U-bed'))[mask]),
            pressureRMS=rms((Y-x('P-bed'))[mask]),corr=corr(z[mask],signed[mask]),
            ridgeFootprint=float(np.mean(active[mask]))))
    for item in entries:
        name=item['id']
        assert item['inventory']==inventory['equivalentDepth']
        if name in ['base','restore']:continue
        shifted=x(name+'-signed')
        diff=Y-x(name+'-bed')
        assert abs(rms(diff)-item['delta']['responded'])<1e-10
        item.update(peak=residual(diff),mean=float(diff.mean()),flipped=int(np.sum((shifted>0)!=(pre>0))),
                    areas=big(shifted>0),meanAtRidge=float(diff[active].mean()),outsideRMS=rms(diff[~active]))
    assert entries[-1]['signedHash']==entries[0]['signedHash']
    assert entries[-1]['bedHash']==entries[0]['bedHash']
    # Signed, telescoping decomposition. RMS values alone are not additive.
    direct=Y-x('U_holdP-bed')
    via=x('U_holdP-bed')-x('U-bed')
    assert residual(direct+via-(Y-x('U-bed')))<1e-12
    total=Y-x('U-bed')
    viaMass=Y-x('P_mass-bed')
    allP=Y-x('P-bed')
    def share(part,whole):return float((part*whole).sum()/np.sum(whole*whole))
    ids,count=label(signed>0)
    areas=np.bincount(ids.ravel())[1:]
    mediation={}
    for source in ['U','S','F']:
        whole=Y-x(source+'-bed')
        held=x(source+'_holdP-bed')
        part=held-x(source+'-bed')
        assert residual(Y-held+part-whole)<1e-12
        mediation[source]=dict(rms=rms(part),projection=share(part,whole))
    return dict(mediation=mediation,seed=seed,model=model,version=r['generationVersion'],stage=trace,errors=errors,inventory=inventory['equivalentDepth'],
        largest=int(areas.max(initial=0)),land=int(areas.sum()),components=count,
        status=r['status'],strict=r['exported'],eligible=adm['eligible'],reason=r.get('reason'),phase=r.get('phase'),
        phase2=r.get('phase2Data',{}).get('causalSourceReplay','not_run'),
        admission={k:adm[k] for k in ['continents','supportedBodyCount','mountains','passages','shaped','landed','connected','reasons']},
        scores=obs['phase1Scores'],packages=r.get('packages'),hashes=obs['hashes'],sources=obs['morphology']['sourceHashes'],
        shape=shape,bodyEffects=local,preAreas=big(pre>0),ridge=dict(active=int(active.sum()),mean=float(load[active].mean()),
            below01=int(np.sum(active&(load<.1))),peak=float(load.max()),effectiveMean=float(ridge[active].mean())),
        paths=dict(bedGain=amount,bedEffectCorrelation=corr(z,dY),corrBedComposite=corr(z,e),corrBedResponded=corr(z,Y),
            corrBedFinal=corr(z,signed),bedRmsOverStd=rms(dY)/float(Y.std()),upliftViaPressureRMS=rms(via),
            upliftViaPressureProjection=share(via,total),pressureViaMassProjection=share(viaMass,allP),
            inRidgeRMS=rms(dY[active]),outsideRidgeRMS=rms(dY[~active])))

def budget(group):
    # Compare identical cells, never rematch bodies after the intervention.
    old,new=group[1:]
    seed=old['seed']
    a,b=[r['model'] for r in (old,new)]
    before,after=[final(seed,m) for m in (a,b)]
    def delta(name):
        return array(seed,b,name)-array(seed,a,name)
    bed=delta('responded')
    volcanic=delta('volcanic')
    level=old['stage']['entries'][0]['datum']-new['stage']['entries'][0]['datum']
    signed=after-before
    erosion=signed-delta('preMarine')
    assert np.abs(bed+volcanic+level+erosion-signed).max()<2.1e-6
    lost=(before>0)&(after<=0)
    active=array(seed,a,'unit')>0
    # Compare the signed pressure term to its direct contribution before clipping.
    direct=.16*(array(seed,b,'load')-array(seed,a,'unit'))
    pressure=delta('pressure')
    assert np.all(direct<=1e-6)
    def means(mask):
        return dict(cells=int(mask.sum()),onRidge=int((mask&active).sum()),
            **{key:float(v[mask].mean()) for key,v in dict(pressure=pressure,
            rawRidgeTerm=direct,baseMass=delta('mass'),bed=bed,volcanic=volcanic,
            marine=erosion,final=signed).items()}) if mask.any() else None
    return dict(seed=seed,seaContribution=level,lost=means(lost),gained=means((before<=0)&(after>0)),
        preMarineLost=int(((array(seed,a,'preMarine')>0)&(array(seed,b,'preMarine')<=0)).sum()),
        preMarineBodies=[r['preAreas'] for r in (old,new)])

def compare(pair):
    old,new=pair
    a,b=[r['shape'] for r in pair]
    return dict(seed=old['seed'],old=old['model'],new=new['model'],
        count=[len(q['bodies']) for q in (a,b)],pair=[max((p['iou64'] for p in q['pairs']),default=None) for q in (a,b)],
        strict=[r['strict'] for r in pair],admission=[r['eligible'] for r in pair])

if __name__=='__main__':
    base=out.parent/'mainland'
    old=set()
    for name in ['measurements','supplement','searches']:
        for row in map(json.loads,gzip.open(base/(name+'.jsonl.gz'))):
            if name=='searches':
                old.update(a['seed'] for a in row['attempts'])
            else:
                old.add(row['seed'])
    assert not old.intersection(samples['fresh'])
    assert samples['fresh']==[(i<<30)|(int(sha256(f'Paths/06-A2/bed/v1/{i}'.encode()).hexdigest()[:8],16)&0x3fffffff) for i in range(4)]
    cases={model:{row['seed']:row for row in readlines(model)} for model in models}
    assert all(set(cases[m])==set(seeds) for m in models)
    previous=json.loads((out.parent/'mainland/stages.json').read_text())
    bySeed={}
    for seed in seeds:
        group=bySeed[seed]=[evidence(seed,m,cases[m][seed]) for m in models]
        for k,r in enumerate(group):
            if k<2 and str(seed) in previous:
                old=previous[str(seed)][r['model']]
                assert old['hashes']==r['hashes'] and old['casePackages']==r['packages']
                assert old['status']==r['status'] and old['strict']==r['strict']
            if k:
                for key in ['initial','material','plates','motion','contacts']:
                    assert group[0]['sources'][key]==r['sources'][key]
                assert group[0]['inventory']==r['inventory']
            if k==2:
                for key in ['uplift','subsidence','fracture']:
                    assert group[1]['sources'][key]==r['sources'][key]
                for key in ['unit','load']:
                    assert np.array_equal(array(seed,models[1],key),array(seed,models[2],key))
    replay=readlines('replay')
    assert len(replay)==5 and all(r['matched'] for r in replay)
    with gzip.GzipFile(out/'interventions.jsonl.gz','wb',mtime=0) as f:
        for group in bySeed.values():
            for record in group:
                f.write((json.dumps(record,separators=(',',':'))+'\n').encode())
    probes=[json.loads(line) for line in (out/'probe.jsonl').read_text().splitlines()]
    assert len(probes)==26
    for p in probes:
        r=bySeed[p['seed']][int(p['finiteContact'])]['ridge']
        assert p['halfStrengthIdenticalPublishedFields'] and p['active']==r['active']
        assert abs(p['mean']-r['mean'])<1e-10
    with (out/'worlds.csv').open('w',newline='') as f:
        writer=csv.writer(f,lineterminator='\n')
        writer.writerow(['seed','cohort','model','export','eligible','phase2','land','largest','major','interior',
          'supported','mountains','passages','connected','maxIoU','admissionReasons','strictFailure'])
        for seed,group in bySeed.items():
            for r in group:
                adm=r['admission']
                writer.writerow([seed,next(k for k,v in samples.items() if seed in v),r['model'],int(r['strict']),int(r['eligible']),
                  r['phase2'],r['land'],r['largest'],len(r['bodyEffects']),sum(not b['border'] for b in r['bodyEffects']),
                  adm['supportedBodyCount'],len(adm['mountains']),len(adm['passages']),adm['connected'],
                  max((p['iou64'] for p in r['shape']['pairs']),default=''),'|'.join(q['code'] for q in adm['reasons']),r['reason']])
    summary=dict(program='bc2e718e5d2d47503a54db0a560d7ffe00413954',samples=samples,replay=replay,
        changes=[budget(group) for group in bySeed.values()],
        comparisons=[compare(group[i:i+2]) for group in bySeed.values() for i in [0,1]],
        maxResidual={k:max(r['errors'][k] for group in bySeed.values() for r in group) for k in bySeed[seeds[0]][0]['errors']})
    (out/'comparisons.json').write_text(json.dumps(summary,indent=2)+'\n')
