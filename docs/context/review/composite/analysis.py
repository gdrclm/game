"""Accounting and identifiability on the measured transects, independent of world admission."""
import json
from pathlib import Path
import sys
import numpy as np
from survey import b, s

folder=Path(sys.argv[1])
def read(name):
    return json.loads((folder/(name+'.json')).read_text())

data=read('transects')
catalog=read('survey')
assert catalog['version']==read('results')['version']
observed={}
for p in data['paths']:
    if not p['zone']:
        continue
    ids=[p['start'],*p['zone']]
    rows=np.array([data['cells'][str(i)][1:] for i in ids])
    # Test the most favorable possible allocation: empty the entire
    # source into the transition, leaving nothing at its old position.
    areas=np.cos(np.deg2rad(89.5-np.array(ids)//360))
    goal=areas[1:]@rows[1:]
    supply=areas[0]*rows[0]
    ratio=supply/np.where(goal>0,goal,np.nan)
    key=p['body'],p['start'],p['face']
    assert key not in observed
    observed[key]=dict(rawSed=float(rows[0,4]),targetSed=float(goal[4]/areas[0]),
                       rockBudget=float(ratio[6]),sedBudget=float(ratio[4]) if goal[4]>0 else None,
                       rockT=float(rows[1:,5].mean()),edge=p['edgeKm'],
                       densityDiff=float(goal[6]/goal[5]-rows[0,6]/rows[0,5]))
def summary(rows):
    out={}
    for name in ['rockBudget','sedBudget','densityDiff']:
        selected=[p for p in rows if p[name] is not None]
        x=np.array([p[name] for p in selected])
        w=np.array([p['edge'] for p in selected])
        out[name]=dict(n=len(x),p=s.q(x,w),below=int((x<(0 if name=='densityDiff' else 1)).sum()))
    return out

cases=read('results')['rows']
hist=json.loads((b.ROOT/'results.json').read_text())['rows']
out=dict(observed=summary(list(observed.values())))
active=[]
for case in cases:
    index={p['key']:p['sample'] for p in case['origins']}
    for r in case['active']:
        o=observed[index[r['source']],r['cell'],r['face']]
        groupSed=r['availableSed'][1]/r['a']
        active.append(dict(**o,groupSed=groupSed,modelT=r['availableRock'][0]/(r['a']+r['b']),lam=r['dilation']))
out['sampled']=summary(active)
out['sampled']['quantilesByOccurrence']={f:s.q(np.array([o[f] for o in active])) for f in ['modelT','rockT','lam']}
out['sampled']['rawDry']=sum(o['rawSed']==0 for o in active)
out['sampled']['groupDry']=sum(o['groupSed']==0 for o in active)
out['sampled']['groupDeficit']=sum(o['groupSed']<o['targetSed'] for o in active)
out['sampled']['distinct']=len({(next(p['sample'] for p in r['origins'] if p['key']==a['source']),a['cell'],a['face']) for r in cases for a in r['active']})
out['observed']['rawDry']=sum(o['rawSed']==0 for o in observed.values())
out['observed']['minimumDensityDiff']=min(o['densityDiff'] for o in observed.values())
out['observed']['multiCell']=sum(len(p['zone'])>1 for p in data['paths'])
out['sampled']['lower']=sum(o['modelT']<o['rockT'] for o in active)
for name,rows in [('old',hist),('new',cases)]:
    group=sum([r['origins' if name=='new' else 'samples'] for r in rows],[])
    crop='crop' if name=='new' else 'clipped'
    out[name]=dict(count=len(group),cut=sum(p['area']-p[crop]>1e-8 for p in group),
                   obscured=sum(p[crop]-p['visible']>1e-8 for p in group),
                   visible=sum(p['visible'] for p in group))
for name in ['wide','approved','center']:
    out[name]={}
    for mode in cases[0]['grids'][name]['states']:
        g=[r['grids'][name]['states'][mode] for r in cases]
        out[name][mode]={k:sum(z[k] for z in g) for k in ['coreArea','interfaces','hidden','split','mixed','positive']}
        out[name][mode]['meanT']=np.mean([z['meanT'] for z in g])
        out[name][mode]['changed']=sum(z.get('changed',0) for z in g)
out['rejected']={k:sum(r['excluded'].get(k,0) for r in cases) for k in sorted(set().union(*(r['excluded'] for r in cases)))}
out['proposed']=sum(r['proposed'] for r in cases)
out['massA1']=sum(r['budgets']['joint']['exportA1'][1] for r in cases)
out['sedimentMoved']=sum(a['availableSed'][1] for r in cases for a in r['active'])
out['rockEngaged']=sum(a['availableRock'][1] for r in cases for a in r['active'])
out['solves']=sum(len(r['water']) for r in cases)*4
out['errors']=dict(resolution=max(r['resolutionError'] for r in cases),
                   balance=max(abs(x) for r in cases for v in r['budgets'].values() for x in v['relative']),
                   piece=max(abs(x) for r in cases for a in r['active'] for x in a['error']),
                   grid=max(v['error'] for r in cases for g in r['grids'].values() for v in g['states'].values() if 'error' in v),
                   area=max(g['projection']['area'] for r in cases for g in r['grids'].values()),
                   **{k:max(abs(v[k]) for r in cases for v in r['water'].values()) for k in ['load','water']})
(folder/'summary.json').write_text(json.dumps(out,indent=1,allow_nan=False)+'\n')
