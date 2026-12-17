"""Cross-phase receipts, masks and deterministic identity checks."""
from pathlib import Path
import json,sys
import numpy as np
from carrier import HERE
from worlds import PAIRS
from report import outcome,phase,delta,load


def compare(src,tmp,i):
    w=PAIRS[i]['integrated']
    seed=str(w['seed'])
    previous=load(HERE.parent/'water-cycle/evidence/integration.json')[i]
    assert previous['seed']==int(seed)
    def read(base,name):
        return load(base/'causal-slip'/'i'/f'{seed}-{name}.json')
    def pair(name):
        return [read(folder,name) for folder in (src,tmp/'pass')]
    r,s=pair('result')
    a,b=pair('natural')
    u,v=pair('evidence')
    assert a['streams']==b['streams']==w['streams'] and a['axes']==b['axes']==w['axes']
    assert r['final']==s['final']==w['final'] and r['regional']==s['regional']==w['regional']
    before,after=pair('maps')
    assert before==after
    passes=read(tmp/'pass','passes')
    assert set(passes)=={w[k]['signed'] for k in ('post','final')}
    out=dict(seed=int(seed),passes=passes,baseline=outcome(r,u),D=previous['after']['status'],
             intervention=outcome(s,v),weatherChanged=a['hashWeather']!=b['hashWeather'])
    assert out['baseline']['status']==previous['before']['status']
    diff={}
    for k,obj in a['fields'].items():
        for key,x in obj.items():
            diff[k+'.'+key]=delta(x,b['fields'][k][key])
    for key,x in a['drainage'].items():
        diff[key]=delta(x,b['drainage'][key])
    diff['classificationIndices']=delta(a['zones']['classificationIndices'],b['zones']['classificationIndices'])
    out['changes']=diff
    assert all(not diff[k]['changed'] for k in ('downstreamCellIndices','temperatureColdLoadField.values',
                                                 'latitudeBandBaselineField.values'))
    row=load(tmp/'wall'/f'{seed}.json')
    assert row==load(HERE/'evidence/wall'/f'{seed}.json')
    with np.load(tmp/'wall'/f'{seed}.npz') as arrays:
        valid=arrays['valid'].ravel()
        assert np.array_equal(valid,arrays['demand'].ravel()>0)
        assert np.array_equal(valid,load(tmp/'wall'/f'{seed}-fields.json')['valid'])
        assert np.array_equal(~valid,np.isnan(arrays['ratio'].ravel()))
        for field,key in [('wetnessField','ratio'),('humidityTransportField','rh')]:
            left,right=[np.array(n['fields'][field]['values']) for n in (a,b)]
            assert np.array_equal(right[~valid],left[~valid])
            assert np.array_equal(right[valid],arrays[key].ravel()[valid].round(6))
        assert not np.any((arrays['z']<=0)&~arrays['valid'])
        out['untreated']=int((~valid).sum())
    if not s['strict']:
        assert s['decision']['verified']
        if s['status']=='geographic':
            assert s['decision']['phase2']=='not_run'
        return out
    new=read(tmp/'pass','phase')
    out['intervention']['phase']=phase(new)
    if r['strict']:
        assert r['imported']['phase0']==s['imported']['phase0']
        old=read(src,'phase')
        out['baseline']['phase']=phase(old)
        for k,signal in [('pressureFieldPackage','pressureSignals'),('environmentalRhythmPackage','rhythmSignals')]:
            def signals(p):
                rows=p[k]['regionalProfiles']
                d={v['profileId']:v[signal] for v in rows}
                assert len(rows)==len(d)
                return d
            x,y=signals(old),signals(new)
            common=x.keys()&y.keys()
            out[k]=dict(common=len(common),changed=sum(x[j]!=y[j] for j in common),
                added=len(y)-len(common),removed=len(x)-len(common),
                bands=[sum(r['recordType']=='climateBands' for r in p[k]['regionalProfiles'])
                       for p in (old,new)])
    return out


if __name__=='__main__':
    d,t=map(Path,sys.argv[1:])
    print(json.dumps([compare(d,t,i) for i in range(len(PAIRS))],indent=1,allow_nan=False))
