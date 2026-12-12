"""Reproduce the tables directly from the checked-in ledger."""
import gzip
import json
from pathlib import Path
from statistics import median
from collections import Counter

root=Path(__file__).parent
records=list(map(json.loads,gzip.open(root/'interventions.jsonl.gz')))
summary=json.loads((root/'comparisons.json').read_text())
samples=summary['samples']

def med(rows,keys):
    return {key:round(median(r[key] for r in rows),7) for key in keys} if rows else {}

for version in ['default','mainland','transmission']:
    rows=[r for r in records if r['model']==version]
    print(version)
    for group,seeds in {**samples,'all':sum(samples.values(),[])}.items():
        cases=[r for r in rows if r['seed'] in seeds]
        assert len(cases)==len(seeds)
        print(group, sum(r['strict'] for r in cases),sum(r['eligible'] for r in cases),
              sum(r['status']=='accepted' for r in cases))
    print(Counter(q['code'] for r in rows for q in r['admission']['reasons']))
    print('ridge',sum(r['ridge']['active'] for r in rows),sum(r['ridge']['below01'] for r in rows))
    print('paths',med([r['paths'] for r in rows],rows[0]['paths']))
    for source in 'USF':
        print(source,'via P',med([r['mediation'][source] for r in rows],['rms','projection']))
    for border in [False,True]:
        bodies=[b for r in rows for b in r['bodyEffects'] if b['border']==border]
        print('border',border,len(bodies),med(bodies,['bedRMS','ridgeRMS','upliftRMS','pressureRMS']))
    print('shape',med([b for r in rows for b in r['shape']['bodies']],
        ['area','perimeter','pOverA','elongation','curvature8','straight12','compactness']))
    for group in zip(*[r['stage']['entries'][1:-1] for r in rows],strict=True):
        assert len({q['id'] for q in group})==1
        print(group[0]['id'],round(median(q['delta']['responded'] for q in group),7),
              median(q['flipped'] for q in group))

changes=summary['changes']
count=sum(c['lost']['cells'] for c in changes)
print('lost',count,'at ridge',sum(c['lost']['onRidge'] for c in changes),
      'gained',sum(c['gained']['cells'] for c in changes if c['gained']))
print('weighted changes on lost cells')
for key in ['pressure','rawRidgeTerm','baseMass','bed','volcanic','seaContribution','marine','final']:
    print(key,sum(c['lost']['cells']*(c if key=='seaContribution' else c['lost'])[key] for c in changes)/count)
print('residuals',summary['maxResidual'])
