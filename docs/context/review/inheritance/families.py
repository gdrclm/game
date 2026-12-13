"""Incidence on the same inherited dry component, substrate, contact, peak or sea.
These predicates overlap. No inferred transitive closure or spatial cutoff.
"""
from collections import defaultdict
from itertools import combinations
from pathlib import Path
import math,json,gzip,statistics
root=Path(__file__).resolve().parent
def summary(v):
    return [len(v),min(v),statistics.median(v),max(v)]
def refs(r,name):
    return {i for i,w in r[name] if (i>=0 if name in ('ridge','fracture') else i!=0)}
def record(r):
    return [r['cells'],r['columns'][0],r['columns'][1],r['columns'][2],r['bed'][1],
        r['tectonic'],r['terms']['volcanic'][1],r['terms']['wave'][1],r['terms']['fault'][1]]
def relation(a,b):
    common=lambda name:bool(refs(a,name)&refs(b,name))
    if common('material'):yield 'material'
    if common('fracture'):yield 'fracture'
    if common('ridge'):yield 'ridge'
    if common('inherited'):yield 'inherited'
    if a['portSea'] is not None and a['portSea']==b['portSea']:yield 'transport'
    if common('peak'):yield 'peak'
    if common('noWave') and (a['drowned']['noWave']<a['cells'] and b['drowned']['noWave']<b['cells']):
        yield 'sameComponentWithoutWave'
    if a['peak'] and b['peak'] and not any(common(k) for k in ('peak','material','fracture','ridge','inherited')):
        yield 'disjointObservedSources'
out={}
for seed,data in json.load(gzip.open(root/'islands.json.gz')).items():
    rows=[r for r in data['bodies'] if not r['edge'] and r['marine']]
    groups=defaultdict(list)
    for r in rows:
        groups['all'].append(record(r))
        groups['submergedWithoutVents' if r['drowned']['noVent']==r['cells'] else 'remnant'].append(record(r))
        for j,_ in r['peak']:groups['peak-'+str(j)].append(record(r))
    pairs=defaultdict(list)
    for a,b in combinations(rows,2):
        for k in relation(a,b):
            pairs[k].append([math.dist(a['center'],b['center']),min(a['cells'],b['cells'])/max(a['cells'],b['cells']),a['id'],b['id']])
    out[seed]=dict(groups={k:[summary(x) for x in zip(*v)] for k,v in groups.items()},
        pairs={k:dict(distance=summary([x[0] for x in v]),ratio=summary([x[1] for x in v]),nearest=min(v),farthest=max(v))
               for k,v in pairs.items()})
    print(seed,[(k,len(pairs[k]),round(out[seed]['pairs'][k]['ratio'][2],3)) for k in ['peak','disjointObservedSources'] if k in pairs],
          [(k,[round(q[2],4) for q in out[seed]['groups'][k][:7]]) for k in ['submergedWithoutVents','remnant']])
(root/'families.json').write_text(json.dumps(out,indent=1)+'\n')
