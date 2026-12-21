"""Audit the archived witness, repeat, coupled budgets and single-factor controls."""
import sys,json
from pathlib import Path
import numpy as np
from pin import PAIRS,SHAPE,digest,KM
from sphere import Planet,N
from observations import maps,ORDER,LAB
from basin import KGM

HERE=Path(__file__).resolve().parent
OLD=HERE.parent/'planetary/evidence'


def read(path):
    return json.loads(path.read_bytes())


def describe(p,pack,row):
    seasons=row['seasons']
    assert len(seasons)==12 and all(a['end']==b['start'] for a,b in zip(seasons,seasons[1:]))
    assert seasons[-1]['end']==row['identity']['end'] and seasons[8]['start']==row['identity']['start']
    assert all(x['worst']<1e-9 and abs(x['residual'])<1e-9 for x in seasons)
    assert row['flow']['maxCFL']<=1 and row['flow']['relativeError']<1e-10
    for s in seasons:
        assert max(map(abs,s['balances'].values()))<1e-8
        assert abs(sum(s['stocks'].values())/row['initialKgM2']-1)<1e-9
    z=pack['z']
    if 'lake' in pack:
        assert row['identity']['version']==LAB
        assert digest(*(pack[k] for k in ORDER))==row['observationHash']
        assert np.isclose(row['initialKgM2'],KGM*row['W'],rtol=1e-14)
        assert np.isclose(row['W'],np.maximum(-z,0).mean(),rtol=1e-14)
        assert np.array_equal(pack['wetFraction'],(z<=0)|(pack['lake']>0))
        assert not np.any((z<=0)&(pack['lake']>0))
    ppt=(pack['rain']+pack['snowfall']).sum(axis=0)
    assert np.isclose(ppt.mean(),row['years'][-1]['mean'])
    assert np.allclose(pack['snow'][1:]-pack['snow'][:-1],
        (pack['snowfall']-pack['melt'])[1:],atol=1e-8,rtol=1e-11)
    belt=(abs(p.lat)<np.pi/12)&(z<=0)
    assert np.ptp(pack['temperature'][:,belt])<1e-10
    def band(mask):
        r=ppt[mask]
        return dict(cells=len(r),dryAt1e_9=int((r<1e-9).sum()),median=np.median(r),mean=r.mean())
    trend=[]
    for year in range(3):
        part=seasons[4*year:4*year+4]
        trend.append(dict(snow=part[-1]['stocks']['snow'],peak=part[-1]['peakSnow'],
            **{k:sum(r['means'][k] for r in part) for k in ('melt','snowfall','rain','evap','returned')}))
    obs=maps(pack)
    return dict(mean=ppt.mean(),peak=ppt.max(),top328=row['years'][-1]['top328'],
        byAltitude=row['years'][-1]['altitudeShares'],maxImbalance=max(a['worst'] for a in seasons),
        maxCFL=row['flow']['maxCFL'],trend=trend,openTropics=band(belt),
        otherWater=band((~belt)&(z<=0)),unmetMean=np.nanmean(obs['unmet']),
        saturation=obs['saturation'].mean(),warmFilm=pack['film'][-1].mean(),
        warmOcean=pack['open'][-1].mean(),snow9642=pack['snow'][-1,9642],
        film20148=pack['film'][-1,20148],elevation20148Km=z[20148]*KM,
        snow9642Km=z[9642]*KM,perennialCold=int((pack['temperature'].max(axis=0)<273.15).sum()))


def delta(x,y):
    # Comparison to y, aggregate season fields over the same physical cell addresses.
    a,b=[(v['rain']+v['snowfall']).sum(axis=0) for v in (x,y)]
    return dict(relativeL1=abs(a-b).sum()/b.sum(),peakDifference=a.max()-b.max(),
        snowEndL1=abs(x['snow'][-1]-y['snow'][-1]).mean(),
        meanAbsoluteTerrainKm=abs(x['z']-y['z']).mean()*KM,
        seaMaskChanges=int(np.sum((x['z']<=0)!=(y['z']<=0))))


def main(t,u):
    p=Planet()
    original=list(map(json.loads,(u/'original.jsonl').read_text().splitlines()))
    assert len(original)==4
    result=[]
    for pair,orig in zip(PAIRS,original):
        seed=pair['integrated']['seed']
        assert seed==orig['seed']
        old=read(OLD/'bindings'/f'{seed}-admission.json')
        assert all(old[k]==v for k,v in orig.items())
        name=str(seed)
        for suffix in ('.npz','.json','-owners.json','-strategy.json','-strategy.npz'):
            assert (u/'joint'/(name+suffix)).read_bytes()==(u/'repeat'/(name+suffix)).read_bytes()
        new=read(u/'joint'/f'{seed}-strategy.json')
        o=read(u/'joint'/f'{seed}-owners.json')
        a=read(t/'planet'/f'{seed}.json')
        b=read(u/'joint'/f'{seed}.json')
        assert a['W']==b['W'] and a['identity']['streams']==b['identity']['streams']
        assert a['identity']['mesh']==p.hash==b['identity']['mesh']
        assert new['identity']==b['identity'] and new['observationHash']==b['observationHash']
        assert not o['strict']['exported'] and o['strict']['status']=='blocked_at_intake'
        assert new['usefulness']['minimum']==.30
        x,y=[dict(np.load(folder/f'{seed}.npz')) for folder in (t/'planet',u/'joint')]
        left,right=describe(p,x,a),describe(p,y,b)
        assert np.allclose(p.drainage(y['z'])[0].ravel(),y['down'])
        if seed==1168653571:
            assert round(left['snow9642'])==104799
        if seed==2027109451:
            assert round(left['film20148'])==108652
        routes=new['transport']
        for c in routes['closures']:
            assert c['blockedKm'] is None or c['blockedKm']>c['km']
        row=dict(seed=seed,W=a['W'],exactFiles=5,legacyL=old['legacyStatus'],atlas1=left,
            atlas2=right,change=delta(y,x),water=b['seasons'][-1]['basins'],
            lake20148=y['lake'][-1,20148],oldGeography=old['eligible'],
            newGeography=new['eligible'],unknown=new['unknown'],survey=new['experimentalFailures'],
            shore=[new['regional'][k] for k in ('shaped','landed')],criteria=new['tests'],
            oldLegs=len(old['transport']['legs']),newLegs=len(routes['legs']),
            closures=len(routes['closures']),score=new['usefulness']['rawScore'],
            visits=o['visits'],strict=o['strict']['status'])
        if seed==2027808484:
            row['controls']={}
            for mode in ('half','closed','wind','warmFall'):
                c=read(u/mode/f'{seed}.json')
                v=dict(np.load(u/mode/f'{seed}.npz'))
                assert c['geology']==b['geology'] and c['initial']==b['initial']
                assert c['identity']['steps']==b['identity']['steps']*(2 if mode=='half' else 1)
                assert (c['identity']['flux']==b['identity']['flux'])==(mode!='wind')
                if mode=='closed':
                    assert not v['lake'].any() and y['lake'].any()
                row['controls'][mode]=dict(measures=describe(p,v,c),difference=delta(v,y),
                    steps=c['identity']['steps'],end=c['identity']['end'])
        result.append(row)
    return result


if __name__=='__main__':
    print(json.dumps(main(*map(Path,sys.argv[1:])),allow_nan=False,indent=1))
