"""Reconcile the strict outcomes. No phase inferred on missing packages."""
import json,sys
from pathlib import Path
import numpy as np
from worlds import PAIRS,HOME


def load(path):
    return json.loads(path.read_bytes())


def delta(x,y):
    a,b=map(np.asarray,(x,y))
    assert a.shape==b.shape and np.isfinite(a).all() and np.isfinite(b).all()
    return dict(changed=int((a!=b).sum()),maxAbs=float(abs(a-b).max()))


def outcome(r,e):
    assert r['strict']==bool(e['replayHash'])==bool(r.get('imported'))
    if not r['strict']:
        assert r['decision']['verified']
    return dict(status=r['status'],strict=r['strict'],decision=r.get('decision'),
                imported=r.get('imported'),evidence=e,
                admission={k:r['admission'][k] for k in ('eligible','reasons','connected')},
                routes=r['routes'],rivers=r['rivers'])


def phase(p):
    report=p['validationReport']
    assert report['finalStatus']=='pass'
    check=next(c for c in report['designChecks']['checks'] if c['checkId']=='phase2.design.tension_vs_relief')
    out=dict(design=check['meta'])
    for k in ('pressureFieldPackage','environmentalRhythmPackage'):
        out[k]={s:x['value'] if 'value' in x else x['summary']['mean']
                for s,x in p[k]['synthesized'].items()}
    return out


def compare(src,tmp,i):
    w=PAIRS[i]['integrated']
    seed=str(w['seed'])
    def path(folder,key):
        return folder/'causal-slip'/'i'/f'{seed}-{key}.json'
    target=tmp/'pass'
    def read(f,k):
        return load(path(f,k))
    data=tmp/'data'
    ledger=load(data/(seed+'.json'))
    assert ledger==load(HOME/'evidence'/(seed+'.json'))
    for tag in ('.json','-fields.json'):
        assert (data/(seed+tag)).read_bytes()==(tmp/'replay'/(seed+tag)).read_bytes()
    with np.load(data/(seed+'.npz')) as a,np.load(tmp/'replay'/(seed+'.npz')) as b:
        assert a.files==b.files and all(np.array_equal(a[k],b[k]) for k in a)
    r,s=[read(f,'result') for f in (src,target)]
    n,m=[read(f,'natural') for f in (src,target)]
    assert r['status']==w['status']
    assert n['axes']==m['axes'] and n['streams']==m['streams']
    assert read(src,'maps')==read(target,'maps')
    passes=read(target,'passes')
    assert set(passes)=={w[k]['signed'] for k in ('post','final')}
    out=dict(seed=int(seed),passes=passes,before=outcome(r,read(src,'evidence')),
             after=outcome(s,read(target,'evidence')),weatherChanged=n['hashWeather']!=m['hashWeather'])
    changes={}
    for k,obj in n['fields'].items():
        for key,v in obj.items():
            changes[k+'.'+key]=delta(v,m['fields'][k][key])
    for key,v in n['drainage'].items():
        changes[key]=delta(v,m['drainage'][key])
    assert changes['downstreamCellIndices']['changed']==changes['temperatureColdLoadField.values']['changed']==0
    assert changes['wetnessField.values']['changed']==ledger['changed']
    changes['classificationIndices']=delta(n['zones']['classificationIndices'],m['zones']['classificationIndices'])
    out['changes']=changes
    with np.load(data/(seed+'.npz')) as grid:
        cold=(grid['z']>0)&(grid['t']<.28)&(grid['wet']>=.52)
        snow=np.stack([grid[f'snow2_{j}'] for j in range(4)])
        out['coldWet']=dict(total=int(cold.sum()),
            atAllFourEnds=int((cold&(snow.min(axis=0)>0)).sum()),
            atSomeEnd=int((cold&(snow.max(axis=0)>0)).sum()),
            lateDry=int((cold&(grid['precip']<1)).sum()),
            medianAnnualP=float(np.median(grid['precip'][cold])),
            medianColumnFraction=float(np.median(grid['rh'][cold])))

    if not s['strict']:
        assert r['decision']==s['decision'] and s['decision']['phase2']=='not_run'
        return out
    new=read(target,'phase')
    out['after']['phase']=phase(new)
    if r['strict']:
        old=read(src if path(src,'phase').exists() else src/'replay','phase')
        assert r['imported']['phase0']==s['imported']['phase0']
        out['before']['phase']=phase(old)
        for k,signal in [('pressureFieldPackage','pressureSignals'),('environmentalRhythmPackage','rhythmSignals')]:
            def signals(p):
                rows=p[k]['regionalProfiles']
                d={v['profileId']:v[signal] for v in rows}
                assert len(rows)==len(d)
                return d
            a,b=signals(old),signals(new)
            same=a.keys()&b.keys()
            out[k]=dict(common=len(same),added=len(b)-len(same),removed=len(a)-len(same),
                        changed=sum(a[key]!=b[key] for key in same))
            out[k]['climateBandCounts']=[sum(r['recordType']=='climateBands' for r in p[k]['regionalProfiles'])
                                         for p in (old,new)]
            assert out[k]['changed']>0
    return out


if __name__=='__main__':
    src,tmp=map(Path,sys.argv[1:])
    print(json.dumps([compare(src,tmp,i) for i in range(len(PAIRS))],indent=1,allow_nan=False))
