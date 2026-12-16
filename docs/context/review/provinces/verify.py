"""Gate publication of the limited K evidence set. Never evaluate world suitability here."""
from pathlib import Path
import gzip,json,sys
D=Path(sys.argv[1])
K=Path(__file__).resolve().parent
def read(p):return json.loads(p.read_bytes())
keys=read(K/'keys.json')
pre=read(K/'pre.json')
rows=read(D/'comparison.json')
islands=json.load(gzip.open(D/'footprints.json.gz'))
assert len(rows)==len(pre)==7
count=0
for i,(row,original) in enumerate(zip(rows,pre,strict=True)):
    stream=row['stream']
    s=row['seed']
    assert stream==('historical' if i<6 else 'causal')
    assert s==str(keys[i%6]['seed'])
    expected={'pairs'}
    if i==0:expected.add('null')
    if i==6:expected.add('J')
    assert {k for k,v in row['runs'].items() if 'world' in v}==expected
    for name in expected:
        w=row['runs'][name].pop('world')
        a=w['admission']
        r=w['regional']
        assert r['registry']==row['results'][name]['root']['registry']
        assert r['macro']+r['fine']==32768 and max(r['layerErrors'])<1e-10
        assert abs(w['final']['water'])<1e-11 and w['final']['load']<1e-11
        assert bool(w['evidence']['replayHash'])==bool(w['imported'])==w['strict']
        if w['strict']:
            assert w['imported']['status']=='pass'
            assert w['imported']['phase0']==keys[i%6][stream]['profile']
            assert w['imported']['pressure']!=w['imported']['rhythm']
        else:
            assert w['phase']=='phase1' and 'continents' in w['evidence']['error']
            assert 'continent_count' in [item['code'] for item in a['reasons']]
        assert len(islands[stream+'-'+name+s])==a['extent']['emergent']
        count+=1
    assert row==original
assert count==len(islands)==9
print('21 initial solutions, 9 geographic outputs and all strict/failure witnesses verified')
