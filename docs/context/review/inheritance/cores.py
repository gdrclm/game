"""Registry polygons vs area-majority graph. A union never merges source IDs."""
import json,sys
from pathlib import Path
from collections import Counter
import shapely as sh
import numpy as np
from scipy import ndimage
root=Path(__file__).resolve().parent
sys.path.insert(0,str(root.parent/'bounded'))
from native import generate
from source import S,catalog
D=Path(sys.argv[1])
db=catalog(D)
rows={}
for row in json.loads((root.parent/'bounded/results.json').read_text())['rows'][:6]:
    s=str(row['seed'])
    reg=json.loads((D/(s+'-registry.json')).read_bytes())
    pieces,records,info=generate(row['key'],db)
    assert info['hash']==reg['source']
    qs=json.loads((D/'jr/i'/(s+'-maps.json')).read_bytes())
    q=np.array(qs['q']).reshape(128,256)
    def patches(mask):
        l,n=ndimage.label(mask)
        out=[]
        for i in np.argsort(-np.bincount(l.ravel())[1:])[:3]+1:
            ids=np.flatnonzero(l==i)
            a=Counter()
            for j in ids:
                for p,w in reg['cells'][j]:
                    if records[p][1]=='core':a[pieces[p].source]+=w
            assert abs(sum(a.values())-q.ravel()[ids].sum())<1e-8
            out.append(dict(anchor=int(ids[0]),size=len(ids),sources=a.most_common()))
        return out
    owners={}
    for p,r in zip(pieces,records):
        if r[1]=='core':owners.setdefault(p.source,[]).append(p.polygon)
    # A precision diagnostic only, never a new support raster.
    total=sum(p.area for ps in owners.values() for p in ps)/S**2
    checks=[]
    for step in (1e-11,1e-12):
        shape=sh.union_all([p for ps in owners.values() for p in ps],grid_size=step*S)
        assert abs(shape.area/S**2-total)<1e-6
        checks.append(dict(step=step,count=len(sh.get_parts(shape)),largest=max(sh.area(sh.get_parts(shape)))/S**2))
    rows[s]=dict(continuous=checks,area=total,initial=patches(q>.5),
        final=patches((q>.5)&(np.array(qs['final']).reshape(128,256)>0)))
    print(s,checks,flush=True)
(root/'cores.json').write_text(json.dumps(rows,indent=1)+'\n')
