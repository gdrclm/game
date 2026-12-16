"""L2. Reconcile complete and rejected builds without inferring climate on unbuilt inputs."""
from pathlib import Path
import json
import sys
import numpy as np
from scipy.ndimage import distance_transform_cdt, label
from precursor import HERE, KEYS, N

BASE, SLIP, AXIS, REPLAY = 'causal-base','causal-slip','axis/causal-slip','replay/causal-slip'


def load(folder, case, i, name):
    sub = '' if name in ['pre','field'] else 'j' if name == 'capture' else 'i'
    return json.loads((folder/case/sub/f"{KEYS[i]['seed']}-{name}.json").read_bytes())


def delta(x,y):
    a,b = np.asarray(x),np.asarray(y)
    assert a.shape == b.shape and np.isfinite(a).all() and np.isfinite(b).all()
    return dict(cells=int(np.count_nonzero(a!=b)),maxAbs=float(np.max(abs(a-b))))


def conditions(maps,n):
    f = n['fields']
    arr = np.asarray
    z = arr(maps['final'])
    t = arr(f['temperatureColdLoadField']['values'])
    w = arr(f['wetnessField']['values'])
    land = z > 0
    assert np.array_equal(land, f['climateStressField']['landCellMaskValues'])
    assert int(land.sum()) == n['runoff']['landCellCount']
    form = arr(maps['mountains'])
    masks = dict(cold=t<.28, temperate=(t>=.46)&(t<.62), dry=w<.34, arid=w<.16,
                 warmHumid=(t>=.76)&(w>=.52), tropicalHumid=(t>=.9)&(w>=.52),
                 mountains=form==6, incised=form==8, coldValley=(form==8)&(t<.28),
                 coldMoistValley=(form==8)&(t<.28)&(w>=.52))
    return {k:v&land for k,v in masks.items()}


def full(folder,case,i):
    get = lambda tag:load(folder,case,i,tag)
    r,m,n,e = map(get,['result','maps','natural','evidence'])
    a = r['admission']
    assert bool(r['strict']) == bool(e['replayHash'])
    assert r['pre'] == get('pre')['pre']
    if not r['strict']:
        assert r['decision']['verified']
    q = r['regional']
    assert q['macro']+q['fine']==N and max(q['layerErrors'])<1e-10
    assert abs(r['final']['water'])<1e-10 and r['final']['load']<1e-10
    out = {k:v for k,v in r.items() if k not in ('admission','scores','pre','publication')}
    out.update(evidence=e, axes=n['axes'],streams=n['streams'],admission={k:a[k] for k in (
        'eligible','continents','supportedBodyCount','passages','shaped','landed','connected','reasons')},
        islands=len(a['bodies']),runoff=n['runoff'],weatherRoutes=n['marine'])
    forms = get('capture')['fields']
    bed = forms['macroSeafloorFormField']
    assert forms['macroLandformField']['valueEncoding'][8]=='incised_valley'
    assert forms['macroLandformField']['valueEncoding'][6]=='mountain'
    counts = np.bincount(bed['values'],minlength=len(bed['valueEncoding']))
    assert counts[0] == N-r['final']['wet']
    out['seafloor'] = dict(zip(bed['valueEncoding'],counts.tolist()))
    masks = conditions(m,n)
    out['conditions'] = {k:int(mask.sum()) for k,mask in masks.items()}
    out['largestPatch'] = {}
    out['largestPatch8'] = {}
    for key,mask in masks.items():
        mask = mask.reshape(128,256)
        cc,count = label(mask)
        out['largestPatch'][key] = int(max(np.bincount(cc.ravel())[1:],default=0))
        assert cc.shape==(128,256) and mask.sum()==out['conditions'][key]
        diag,_ = label(mask,structure=np.ones((3,3)))
        out['largestPatch8'][key] = int(max(np.bincount(diag.ravel())[1:],default=0))
    # Eight-neighbor distance >4 is beyond the current four upwind samples.
    land = np.array(m['final'])>0
    inland = distance_transform_cdt(land.reshape(128,256),metric='chessboard').ravel()>4
    vapor = np.array(n["fields"]["humidityTransportField"]["values"])
    wet = np.array(n['fields']['wetnessField']['values'])
    out['wetnessByDistance'] = {}
    for key,mask in [('near',land&~inland), ('far',inland), ('coldValley',masks['coldValley'])]:
        out['wetnessByDistance'][key] = dict(n=int(mask.sum()),dry=int((mask&masks['dry']).sum()),
            maxTransport=float(vapor[mask].max()) if mask.any() else None,
            wetness=np.percentile(wet[mask],[0,50,100]).tolist() if mask.any() else [])
    z = np.asarray(m['final'])
    out['ranges'] = {}
    for key,vals in [('signed',z),('depth',-z[z<=0]),('runoff',n['drainage']['runoffPotentialByCell'])]+[
            (k,v['values']) for k,v in n['fields'].items() if 'values' in v]:
        out['ranges'][key] = np.percentile(vals,[0,50,100]).tolist()
    return out


def compare(folder,x,y):
    pair = lambda name:[load(folder,case,0,name) for case in (x,y)]
    a,b = pair('natural')
    m,p = pair('maps')
    assert a['streams'] == b['streams']
    axes = [k for k in a['axes'] if a['axes'][k]!=b['axes'][k]]
    assert axes == (['environmentalVolatility'] if y==AXIS else [])
    stages = {k:delta(m[k],p[k]) for k in ('q','B','rise','pre','abrasion','post','final')}
    stages['shore'] = int(np.count_nonzero((np.array(m['final'])>0)!=(np.array(p['final'])>0)))
    for k,obj in a['fields'].items():
        for key,v in obj.items():
            stages[k+'.'+key]=delta(v,b['fields'][k][key])
    for key,v in a['drainage'].items():
        stages[key]=delta(v,b['drainage'][key])
    if y==AXIS:
        assert all(stages[k]['cells']==0 for k in ['q','B','rise','pre','latitudeBandBaselineField.values'])
        assert stages['stormCorridorField.values']['cells']>0
        assert all(stages[k]['cells']==0 for k in ('post','wetnessField.values',
            'temperatureColdLoadField.values','runoffPotentialByCell'))
        assert stages['seasonalityField.values']['cells']>0
        u,v = pair('phase')
        fields = [t['g'] for t in pair('capture')]
        def route(g):
            return {r['routeId']:r['legs'] for r in g['marineRouteGeometry']}
        ra,rb = map(route,fields)
        stages['routes'] = dict(common=len(ra.keys()&rb.keys()),removed=sorted(ra.keys()-rb.keys()),
            added=sorted(rb.keys()-ra.keys()),changed=sorted(k for k in ra.keys()&rb.keys() if ra[k]!=rb[k]))
        def lines(routes):
            return {tuple(tuple(l['vertices']) for l in legs) for legs in routes.values()}
        stages['routes'].update(commonPolylines=len(lines(ra)&lines(rb)),
            before=len(lines(ra)),after=len(lines(rb)),
            first=[[[leg['fromLandCellIndex'],leg['toLandCellIndex'],leg['travelMacroCells']]
                    for leg in routes['macro_route_001']] for routes in (ra,rb)])
        assert m['projection']==p['projection']
        s,t = [np.fromfile(folder/case/'i'/f"{KEYS[0]['seed']}.f32",dtype='<f4') for case in (x,y)]
        stages['fine'] = delta(s,t)
        stages['fineShore'] = int(np.count_nonzero((s>0)!=(t>0)))
        stages['fineOpen'] = int(np.count_nonzero(np.array(m['open'])!=np.array(p['open'])))
        stages['operators'] = {}
        for op in ('wave','noWave','fault','volcanic','noLocal'):
            stages['operators'][op] = delta(*[np.fromfile(folder/case/'j'/f"{KEYS[0]['seed']}-{op}.f32",
                dtype='<f4') for case in (x,y)])
        assert stages['operators']['wave']['cells']>0
        assert all(stages['operators'][k]['cells']==0 for k in ('noWave','volcanic','fault','noLocal'))
    else:
        u,v = load(folder,BASE,0,'phase'),load(folder,REPLAY,0,'phase')
    for pkg,signal in [('pressureFieldPackage','pressureSignals'),('environmentalRhythmPackage','rhythmSignals')]:
        def signals(record):
            return {r['profileId']:r[signal] for r in record[pkg]['regionalProfiles']}
        before,after = signals(u),signals(v)
        assert all(len(signals(t))==len(t[pkg]["regionalProfiles"]) for t in (u,v))
        changed = sorted(k for k in before.keys()&after.keys() if before[k]!=after[k])
        stages[pkg] = dict(common=len(before.keys()&after.keys()),
            added=sorted(after.keys()-before.keys()),removed=sorted(before.keys()-after.keys()),
            changed=len(changed),example=None if not changed else
            [changed[0],before[changed[0]],after[changed[0]]],
            synthesis={k:[r['value'] if 'value' in r else r['summary']['mean']
                          for r in (v1,v[pkg]['synthesized'][k])] for k,v1 in u[pkg]['synthesized'].items()})
    assert any(stages[k]['changed'] for k in ('pressureFieldPackage','environmentalRhythmPackage'))
    return stages


def summary(folder):
    pairs=[]
    for i in range(4):
        get = lambda tag:[load(folder,case,i,tag) for case in (BASE,SLIP)]
        a,b = get('pre')
        assert all(a[k]==b[k] for k in ('seed','stock','kinematics'))
        x,y = get('field')
        change = {k:delta(x[k],y[k]) for k in ('q','B','bed','rise','support','pre')}
        assert change['bed']['cells']>0
        for row in (a,b):
            assert row['renamed'] and row['restored']
            assert row['doubleWater']['level'] > row['pre']['level']
            for v in ('pre','bed','doubleWater'):
                assert abs(row[v].get('error',row[v].get('water')))<1e-10
                assert row[v]['load']<1e-10
        change['shore'] = int(np.count_nonzero((np.array(x['pre'])>0)!=(np.array(y['pre'])>0)))
        pairs.append(dict(base=a,slip=b,change=change,integrated=full(folder,SLIP,i)))
    for name in ['natural','result','evidence','maps','proof']:
        assert load(folder,SLIP,0,name) == load(folder,REPLAY,0,name)
    archived = json.loads((HERE.parent/'provinces/comparison.json').read_text())
    k = next(r for r in archived if int(r['seed'])==KEYS[0]['seed'] and r['stream']=='causal')['runs']['pairs']
    assert all(k['input'][v]==pairs[0]['slip'][v] for v in ('seed','kinematics','stock'))
    return dict(pairs=pairs,baseFull=full(folder,BASE,0),axisFull=full(folder,AXIS,0),replay=True,
                slipDelta=compare(folder,BASE,SLIP),axisDelta=compare(folder,REPLAY,AXIS),
                prior=dict(input=k['input'],world={v:k['world'][v] for v in
                    ('strict','status','admission','rivers','routes','waterLinks','final','origins')}))


if __name__ == '__main__':
    print(json.dumps(summary(Path(sys.argv[1])),indent=1,allow_nan=False))
