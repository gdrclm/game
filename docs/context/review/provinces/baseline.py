"""Re-measure the J replay, including the end-to-end failures. Never change J fixtures."""
from pathlib import Path
import numpy as np
from scipy import ndimage as nd
import json,sys,hashlib,gzip
D=Path(sys.argv[1])
root=Path(__file__).resolve().parent
J=root.parent/'inheritance'
def read(p):return json.loads(p.read_bytes())
def digest(p):return hashlib.sha256(p.read_bytes()).hexdigest()
ledger=read(J/'ledger.json')['worlds']
native=read(root.parent/'bounded/native/results.json')['rows']
def patch(x):
    return int(np.bincount(nd.label(x)[0].ravel())[1:].max(initial=0))
def measure(k,w,index):
    r=D/'jr/i'
    raw=r/(k+'-result.json')
    g=read(raw)
    assert all(v==g[key] for key,v in w['integrated'].items())
    assert g['strict']==bool(g['imported'])
    info=read(D/(k+'-input.json'))
    assert w['info']['macroSeed']==info['macroSeed']
    assert digest(D/(k+'-registry.json'))==w['info']['source']
    z=read(r/(k+'-maps.json'))
    q,land=[np.array(z[x]).reshape(128,256) for x in ('q','final')]
    assert patch(q>.5)==w['core']['max']
    assert patch(land>0)==w['stages']['final']['max']
    assert patch((q>.5)&(land>0))==w['stages']['final']['corePatch']
    assert np.isfinite(land).all()
    core=read(J/'cores.json')[k]
    row=native[index]
    assert str(row['seed'])==k
    origins=row['origins']
    policy=next(x for x in read(J/'policy.json') if x['model']=='J' and str(x['seed'])==k)
    return dict(seed=int(k),savedResult=digest(raw),version=g['version'],macroSeed=info['macroSeed'],
       registry=w['info']['source'],maximum=w['maxSource'],sources=len(origins),
       cropped=sum(o['crop']+1e-8<o['area'] for o in origins),
       hidden=sum(o['visible']+1e-8<o['crop'] for o in origins),continuous=core['continuous'][0]['largest'],
       core=patch(q>.5),upper=w['upper']['max'],largestDry={s:w['stages'][s]['max']
           for s in ('inherited','contact','exchange','arcs','hotSignals','pre','post','final')},
       support=g['publication']['bodies'],strict=g['strict'],geography=g['geography'],
       phase2=g['imported']['phase2'] if g['strict'] else None,policyV2=policy)
a=[measure(k,w,index) for index,(k,w) in enumerate(ledger.items())]
assert len(a)==6 and sum(x['strict'] for x in a)==2 and all(x['policyV2']['reasons'] for x in a)
print(json.dumps(a,indent=1))
