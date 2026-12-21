"""One fixed root per row. Never accept a score or incomplete package by default."""
import json,sys
from pathlib import Path
from hashlib import sha256
import numpy as np
from pin import PAIRS,digest,KM
from sphere import Planet,N
from heritage import LAB,HERE
from comparison import delta
from observations import ORDER
from episodes import audit

OLD=HERE.parent/'atlas2/evidence'


def read(f):
    return json.loads(f.read_bytes())


def describe(p,x,r):
    n=r['identity']['steps']
    assert len(r['seasons'])==12 and r['flow']['maxCFL']<=1
    assert r['flow']['relativeError']<1e-10
    assert r['identity']['mesh']==p.hash
    assert r['identity']['terrain']==sha256(x['z'].astype('<f8').tobytes()).hexdigest()
    assert abs(r['W']-np.maximum(-x['z'],0).mean())<1e-12
    assert digest(*[x[k] for k in ORDER])==r['observationHash']
    assert np.array_equal(x['wetFraction'],(x['z']<=0)|(x['lake']>0))
    assert np.array_equal(x['snow'][-1]>0,x['snow'][-1]!=0)
    assert np.allclose(np.diff(x['snow'],axis=0),(x['snowfall']-x['melt'])[1:],atol=1e-8,rtol=1e-10)
    total=r['initialKgM2']
    end=r['initial']
    for k,row in enumerate(r['seasons']):
        assert end==row['start'] and (k//4+1,k%4)==(row['year'],row['season'])
        end=row['end']
        assert len(row['stocks'])==9 and min(row['stocks'].values())>=0
        assert abs(sum(row['stocks'].values())/total-1)<1e-9 and row['worst']<1e-9
        assert max(map(abs,row['balances'].values()))<1e-8
        m=row['means']
        assert np.isclose(m['terminal']+m['spill'],m['returned'])
        if 'convective' in m:
            assert 0<=m['convective']<=m['condensation']+1e-12
    assert end==r['identity']['end']
    belt=(abs(p.lat)<np.pi/12)&(x['z']<=0)
    precip=(x['rain']+x['snowfall']).sum(0)
    assert np.isclose(precip.mean(),r['years'][-1]['mean'])
    return dict(steps=n,maxCFL=r['flow']['maxCFL'],budget=max(t['worst'] for t in r['seasons']),
        precipitation=r['years'][-1],tropicalWater=int(belt.sum()),dryFraction=float(np.mean(precip[belt]<1e-9)),
        snow9642=float(x['snow'][-1,9642]),height9642Km=float(x['z'][9642]*KM),
        temperature9642=x['temperature'][:,9642].tolist(),meanSnow=[v['stocks']['snow'] for v in r['seasons'][3::4]],
        snowfall=x['snowfall'].sum(0).mean(),melt=x['melt'].sum(0).mean(),surfaceWet=x['wetFraction'][-1].mean(),
        lake=r['seasons'][-1]['basins'],evap=x['evap'].sum(0).mean())


def compare(p,u,t,i,check=True):
    seed=PAIRS[i]['integrated']['seed']
    name=str(seed)
    old=u/'joint'
    joint=t/'joint'
    r0,r=[read(d/(name+'.json')) for d in (old,joint)]
    x0,x=[dict(np.load(d/(name+'.npz'))) for d in (old,joint)]
    assert r0==read(OLD/(name+'.json'))
    assert r0['identity']['streams']==r['identity']['streams'] and len(r['identity']['streams'])==14
    assert r0['W']==r['W'] and r['identity']['version']==LAB
    assert r['geology']==read(HERE/'evidence/ancestors.json')['worlds'][i]['geology']
    a=describe(p,x0,r0)
    b=describe(p,x,r)
    ref=read(OLD/'comparison.json')[i]['atlas2']
    assert a['snow9642']==ref['snow9642']
    assert np.isclose(a['dryFraction'],ref['openTropics']['dryAt1e_9']/a['tropicalWater'])
    assert .90<=a['dryFraction']<.943
    owners=read(joint/f'{seed}-owners.json')
    assert owners['eventClock']==audit(joint/f'{seed}-events.npz',x,r['identity'])
    assert owners['strict']['status']=='blocked_at_intake' and not owners['strict']['exported']
    s=read(joint/f'{seed}-links.json')
    assert s['identity']==owners['checkpoint']['identity']==r['identity']
    assert s['usefulness']['minimum']==.30
    if check:
        for ext in ('.npz','.json','-links.npz','-links.json','-owners.json','-events.npz'):
            assert (joint/(name+ext)).read_bytes()==(t/'repeat'/(name+ext)).read_bytes(),(name,ext)
    row=dict(seed=seed,W=r['W'],atlas2=a,atlas3=b,change=delta(x,x0),
        convectiveMassMean=x['convective'].sum(0).mean(),activeAreaTime=x['activeSeconds'].mean()/(90*86400),
        starts=int(x['starts'].sum()),continents=len(s['continents']),
        supported=sum(m['supported'] for m in s['continents']),mountains=len(s['support']['mountains']),
        families=len(s['support']['families']),recognized=len(s['linkedFamilies']),
        protocolScore=s['legacyMeasure']['score'],ancestryScore=s['usefulness']['rawScore'],
        oldCuts=len(s['atlas2']['independent']['portCuts']),newCuts=len(s['independent']['portCuts']),
        eligibility=s['eligible'],reasons=s['reasons'],unknown=s['unknown'],
        visits=owners['visits'],records={k:v['count'] for k,v in owners['binding'].items()},
        strict=owners['strict']['status'])
    if i==0:
        row['controls']={}
        for mode in ('off','half','warmFall','wind'):
            y=dict(np.load(t/mode/f'{seed}.npz'))
            k=read(t/mode/f'{seed}.json')
            assert k['initial']==r['initial'] and k['geology']==r['geology']
            assert (k['identity']['flux']==r['identity']['flux'])==(mode!='wind')
            assert k['identity']['steps']==r['identity']['steps']*(2 if mode=='half' else 1)
            assert bool(y['convective'].any())==(mode!='off')
            row['controls'][mode]=dict(measures=describe(p,y,k),delta=delta(y,x),end=k['identity']['end'])
    return row


if __name__=='__main__':
    p=Planet()
    print(json.dumps([compare(p,Path(sys.argv[1]),Path(sys.argv[2]),i) for i in range(4)],allow_nan=False,indent=1))
