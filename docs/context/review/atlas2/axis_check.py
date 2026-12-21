"""Separate interventions on the original L downstream run and Atlas-2 upstream run."""
import json
import sys
from pathlib import Path
import numpy as np
from geology import HERE, KEYS, build, drivers
from sphere import Planet


def audit(d,scratch):
    seed = KEYS[0]['seed']
    pinned = json.loads((HERE.parent/'procedural/results.json').read_bytes())['axisDelta']
    roots = [x/'causal-slip' for x in (d,scratch)]
    def pair(name):
        return [json.loads((x/'i'/f'{seed}-{name}.json').read_bytes()) for x in roots]
    def delta(a,b):
        x,y = np.asarray(a),np.asarray(b)
        assert x.shape==y.shape and np.isfinite(x).all() and np.isfinite(y).all()
        return dict(cells=int(np.count_nonzero(x!=y)),maxAbs=float(np.max(abs(x-y))))
    before,after = pair('natural')
    axis = 'environmentalVolatility'
    values = [x['axes'][axis] for x in (before,after)]
    assert values[1]==values[0]+.1
    assert {**before['axes'],axis:values[1]}==after['axes']
    assert before['streams']==after['streams'] and len(before['streams'])==14
    changes = {}
    for key in ('stormCorridorField','seasonalityField','wetnessField','temperatureColdLoadField'):
        changes[key] = delta(*[x['fields'][key]['values'] for x in (before,after)])
        assert changes[key]==pinned[key+'.values']
    assert changes['stormCorridorField']['cells']>0 and changes['seasonalityField']['cells']>0
    assert before['drainage']['runoffPotentialByCell']==after['drainage']['runoffPotentialByCell']
    controls = {}
    for op in ('wave','noWave','fault','volcanic','noLocal'):
        controls[op] = delta(*[np.fromfile(x/'j'/f'{seed}-{op}.f32','<f4') for x in roots])
    assert controls==pinned['operators']
    maps = pair('maps')
    for key in ('B','q','pre','post','rise','abrasion','final'):
        changes[key] = delta(*[x[key] for x in maps])
        assert changes[key]==pinned[key]
    runs = pair('result')
    assert all(r['imported'] and r['status']=='accepted' for r in runs)
    base,trial = pair('evidence')
    assert base['water']!=trial['water'] and base['drainage']==trial['drainage']
    rhythm = [x['environmentalRhythmPackage']['synthesized']['stormRhythm']['summary']['mean']
              for x in pair('phase')]
    assert rhythm==pinned['environmentalRhythmPackage']['synthesis']['stormRhythm']
    assert rhythm[0]!=rhythm[1]
    p = Planet()
    a = build(p,d,0)
    b = build(p,scratch,0,intervene=True)
    assert a['report']==b['report'] and drivers(0,False)==drivers(0,True)
    fields = ['bed','uplift','q','owners','z']
    assert all(np.array_equal(a[k],b[k]) for k in fields)
    assert all(run['pre']['level']==runs[0]['pre']['level'] for run in runs)
    assert before['streams']['macroGeographySeed']==drivers(0,False)['seed']
    return dict(seed=seed,axis=axis,values=values,equalStreams=len(before['streams']),
                legacyL=dict(changes=changes,operators=controls,phase2StormRhythmMean=rhythm,
                             localWaterChanged=True,drainageUnchanged=True,importedBoth=True),
                atlas2Geology=dict(identical=fields,z=a['report']['z'],W=a['report']['W']),
                atlas2StormRhythm=None)


if __name__=='__main__':
    print(json.dumps(audit(*map(Path,sys.argv[1:])),allow_nan=False,indent=1))
