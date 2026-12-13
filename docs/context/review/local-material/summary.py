"""Cross-check all references used in the report and summarize the lab only."""
from pathlib import Path
import json
import sys
from collections import Counter

folder=Path(sys.argv[1])
read=lambda stem:json.loads((folder/(stem+'.json')).read_text())
rows=read('results')['rows']
registry=read('registry')
def collect(name):
    return [t for r in rows for t in r['normal'][name]]
segments=collect('segments')
hot=collect('hot')
basins=collect('basins')
totals=dict(grids=len(rows),contacts=len(segments),faces=sum(s['faces'] for s in segments),
    mixedHints=sum(len(s['types'])>1 for s in segments),threeHints=sum(len(s['types'])==3 for s in segments),
    types=Counter(s['mode'] for s in segments),guides=len(collect('guides')),
    tied=sum(g['equal'] for g in collect('guides')),basins=len(basins),
    fixedBasins=sum(len(t['fixed'])==1 for t in basins),
    selectedBasins=len(collect('final')),basinRoles=Counter(t['fixed'][0] for t in basins if t['fixed']),
    hot=len(hot),fixedHot=sum(len(t['fixed'])==1 for t in hot),
    aperture=Counter(t['base'] for t in hot),changed=sum(t['base']!=t['center'] for t in hot))
for k in ['owners','witnesses','pieces','zeroSediment']:
    totals[k]=sum(r[k] for r in registry)
totals['limitChanges']={k:sum(a!=b for r in rows for a,b in zip(r['low'][k],r['high'][k],strict=True))
    for k in ['hot','segments','basins']}
checks=[]
for r,root,g in zip(rows,registry,read('support'),strict=True):
    assert root['seed']==g['seed']==r['seed']
    assert r['publication']['registry']==r['layer']['registry']==root['registry']
    assert r['publication']['signed']==g['signed']
    assert r['publication']['bodies']==g['lower'] and r['publication']['upper']==g['upper']
    n=r['normal']
    k=r['stats']
    assert all(t['before']==t['after'] and t['source']==t['afterClass'] for t in n['final'])
    assert all(t['divergence'] or t['trials'][0]['strength']!=t['trials'][1]['strength'] or
               t['trials'][0]['strength']==0 for t in n['basins'])
    assert all(g['id'] in {s['id'] for s in n['segments']} for g in n['guides'])
    assert k['siteChange']['displacement']['changed']==0
    assert k['center']['hotspot']==n['ranks']['center']['winner']
    assert k['base']['hotspot']==n['ranks']['aperture']['winner']
    checks.append(dict(seed=r['seed'],faces=sum(s['faces'] for s in n['segments']),basins=len(n['basins']),
        guides=len(n['guides']),winner={key:v and v['winner'] for key,v in n['ranks'].items()},
        wetDry={key:v['wetDry'] for key,v in k.items() if 'wetDry' in v},
        changedSides=r['cross'],major=[x['landCells'] for x in r['layer']['bodies']],
        supported=r['layer']['counts']))
states=[t for r in rows for t in [*(r['stats'][key] for key in ['base','center','upper','polarity']),
                                  *(r['stats']['alternative'][key] for key in ['column','crystalline'])]]
totals['states']=len(states)
for key in ['load','water']:
    totals[key]=max(abs(t[key]) for t in states)
print(totals)
(folder/'summary.json').write_text(json.dumps(dict(totals=totals,checks=checks),indent=1)+'\n')
