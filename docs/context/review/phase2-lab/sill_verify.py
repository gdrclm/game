"""Authenticate the controlled change, replay and timestep response separately."""
from pathlib import Path
import json
import sys
import numpy as np
from air_verify import summary,rollback,read,unpack,fingerprint,Planet,evaluate
from condensable import VERSION
from background import MODE,E


def shadow(data):
    n=data['ticks']
    raw=data['baselines']
    data=[t for t in raw if t['source'] and t['initialKgM2Sum']>0 and t['leeMean']>0]
    assert len(raw)==21 and len(data)==16
    assert len([r for r in raw if not r['source'] and not (r['total'] or r['leeMean'])])==4
    still=raw[-1]
    assert still['source'] and still['km']>0 and still['leeMean']==still['leeFinal']==0.
    by={(r['side'],int(round(r['km'])),r['overturn'],r['steps']):r for r in data}
    assert len(by)==16 and max(r['error'] for r in raw)<1.e-11
    records=[]
    for ot in (False,True):
        for k in (n,2*n):
            a,b=by[1,0,ot,k],by[1,3,ot,k]
            assert a['initialKgM2Sum']==b['initialKgM2Sum']
            assert a['up']<b['up'] and a['leeMean']>b['leeMean'] and a['leeFinal']>b['leeFinal']
            assert b['up']>b['lee']
            delta=0.
            for height,src in [(0,a),(3,b)]:
                other=by[-1,height,ot,k]
                diff=max(abs(src[t]-other[t]) for t in ('leeMean','leeFinal','total','before','up','summit','lee'))
                delta=max(delta,diff)
                assert delta<1.e-10
            records.append(dict(steps=k,overturn=ot,flat=a['leeFinal'],ridge=b['leeFinal'],
                                summit=b['up'],lee=b['lee'],mirror=delta))
    return dict(cases=len(raw),residual=max(r['error'] for r in raw),contrasts=records)


def candidate(p,q,out,s,base,refined):
    mode=MODE if not refined else 'sill-2-16-2-ticks'
    k=2 if refined else 1
    x=summary(p,q,out,s,version=VERSION,mode=mode)
    before=out/base['mode']/str(s)
    after=out/mode/str(s)
    a,m=[read(x.with_suffix('.json')) for x in (before,after)]
    assert fingerprint(a)==base['origin'] and a['origin']==m['origin']==base['surface']
    assert all(a[t]==m[t] for t in ('seed','mesh','profile','W','streams','geology','centres',
                                   'regional','staticHash','support','levels'))
    for t in ('addresses','wind','A','T','flux','carrier','ascents','segments','resolution','stability'):
        assert a['flow'][t]==m['flow'][t]
    assert x['steps']==base['steps']*k and x['ascents']==base['ascents']*k
    assert m['forcing']['seconds']*k==a['forcing']['seconds']
    if not refined:
        assert m['forcing']['clock']==a['forcing']['clock']
    audit=m['saturationTransfer']
    assert audit['attempts']==x['ascents'] and 0<=audit['stepsWithExcess']<=x['ascents']
    assert 0<=audit['peakFraction']<=m['flow']['faceBound']+1.e-12<=1.+1.e-12
    assert audit['totalOver']>=0 and audit['peakLayerExcess']>=0
    stores=m['seasons'][-1]['stocks']
    assert len(stores)==9 and min(stores.values())>=0.
    o=unpack(str(after)+'-observations.npz')
    r=unpack(str(before)+'-observations.npz')
    z=unpack(str(after)+'-terrain.npz')
    assert evaluate(r,z)==base['current']
    if not refined:
        assert np.array_equal(o['temperature'],r['temperature'])
    target=sorted({base['current']['peakCell'],base['old']['peakCell'],x['current']['peakCell']})
    def focus(v,i):
        return {key:float(v[key][8:,i].sum()) for key in
            ('precip','rain','snowfall','condensation','convective','evap','runoff')}
    cells=[dict(cell=i,homogeneous=focus(r,i),profile=focus(o,i)) for i in target]
    def change(L,R):
        u,v=L['precip'][8:].sum(0),R['precip'][8:].sum(0)
        return dict(meanAbsolute=float(abs(u-v).mean()),relativeL1=float(abs(u-v).sum()/u.sum()),
                    relativeGlobal=float((v.sum()-u.sum())/u.sum()),
                    lower=int((v<u).sum()),higher=int((v>u).sum()),equal=int((v==u).sum()),
                    gained=int(((v>0)&(u==0)).sum()),lost=int(((v==0)&(u>0)).sum()))
    result={**x,'referenceLayer':base['origin'],'faceBound':m['flow']['faceBound'],'audit':audit,
            'endStocks':stores,'highs':cells,'flux':m['flow']['flux'],'carrierKey':m['flow']['carrier']}
    if refined:
        first=unpack(str(out/MODE/str(s))+'-observations.npz')
        result['activityClock']=m['activityClock']
        result['fromBaseStep']=change(first,o)
    else:
        result['fromHomogeneous']=change(r,o)
    return result


def confirm(q,out,*,full):
    p=Planet()
    baseline=read(E/'air-1.json')['worlds']
    results=[candidate(p,q,out,item['seed'],item,False) for item in baseline]
    answer=dict(worlds=results,shadow=shadow(read(E/'sill-shadow.json')))
    if full:
        first=baseline[0]
        answer.update(replay=rollback(out,first['seed'],MODE,'sill-replay'),
                      refined=candidate(p,q,out,first['seed'],first,True))
    return answer


if __name__=='__main__':
    print(json.dumps(confirm(Path(sys.argv[1]),Path(sys.argv[2]),full='--partial' not in sys.argv),
                     allow_nan=False,indent=1))
