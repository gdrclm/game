"""Cross-check the published audit and B0 against independent raster component labels."""
import gzip,json,sys
from pathlib import Path
root=Path(__file__).resolve().parent
data=Path(sys.argv[1])
worlds=json.loads((root/'ledger.json').read_bytes())['worlds']
policy=json.loads((root/'policy.json').read_bytes())
islands=json.load(gzip.open(root/'islands.json.gz'))
assert len(worlds)==6 and set(worlds)==set(islands)
for k,x in worlds.items():
    for ext in ['-result.json','-islands.json','.json.gz']:
        assert (root.parent/'segmented'/(k+ext)).read_bytes()==(data/'i'/(k+ext)).read_bytes()
    d=x['integrated']
    assert d['version']=='worldgen-v1-06a2j-inherited'
    assert d['strict']==bool(d['imported'])
    assert x['trials']['rotatedJ']['cells']==0 and x['trials']['missingAfter']==0
    assert x['effects']['regional']['iou']==1
    y=next(r for r in policy if r['model']=='J' and str(r['seed'])==k)
    bodies=islands[k]['bodies']
    assert sum(1 for r in bodies if not r['edge'] and r['marine'])==y['extent']['emergent']
    assert sum(r['cells'] for r in bodies if not r['edge'] and r['marine'])==y['extent']['marineIslandArea']*64
    assert sum(1 for r in bodies if r['record'])==y['records']
    assert sum(1 for r in bodies if r['portSea'] is not None)==y['ports']
    print(k,d['strict'],y['extent']['emergent'],y['landed'])
