"""Reconcile both uplift hashes and count measured land inside the two source bands."""
from collections import Counter
import json
from pathlib import Path
import sys
import gzip
import numpy as np
from forms import decode
from scipy import ndimage

here=Path(__file__).parent
raw=Path(sys.argv[1])

def band(points,sources,key,radius):
    out=np.zeros(len(points),bool)
    for c in sources:
        a,b=np.array(c[key])
        u=b-a
        delta=points-a
        t=np.clip((delta@u)/(u@u),0,1)
        out|=np.sum((delta-t[:,None]*u)**2,axis=1)<=radius**2
    return out

def large(mask):
    labels,n=ndimage.label(mask)
    return (labels!=0)&(np.bincount(labels.ravel())[labels]>=819)

def observe(rows,profile):
    radius=profile['radius']
    rec=dict(seed=profile['seed'],contacts=len(profile['contacts']),radius=radius)
    sources=[c for c in profile['contacts'] if c['potential']>0]
    rec['positive']=len(sources)
    for key in ['centre','face']:
        lengths=np.array([np.linalg.norm(np.diff(c[key],axis=0)) for c in sources])
        rec[key+'Short']=int(np.sum(lengths<2*radius))
        # A projected span can miss the raster frame by half a cell.
        endpoints=np.array([c[key] for c in sources]).reshape(-1,2,2)
        edge=np.minimum(endpoints,[255,127]-endpoints).min(axis=(1,2))
        touches=edge<=.5
        rec[key+'AtFrame']=int(touches.sum())
        rec[key+'FrameLength']=float(lengths[touches].sum())
        rec[key+'Length']=float(lengths.sum())
    for i,(r,name) in enumerate(zip(rows,['c3','finite'])):
        assert r['morphology']['sourceHashes']['uplift']==profile['hashes'][i]
        points=np.argwhere(large(decode(r['morphology']['mask'])))[:,::-1]
        assert len(points)==sum(b['area'] for b in r['bodies'])
        centre=band(points,sources,'centre',radius)
        face=band(points,sources,'face',radius)
        rec[name]=dict(cells=len(points),centre=int(centre.sum()),face=int(face.sum()),
                       centreOnly=int((centre&~face).sum()),faceOnly=int((face&~centre).sum()))
    return rec

def rollup(data):
    sums=Counter()
    for r in data:
        sums.update({k:v for k,v in r.items() if k not in ['seed','radius','finite','c3']})
    for key in ['c3','finite']:
        totals=Counter()
        for r in data: totals.update(r[key])
        sums[key]=dict(totals)
    return sums

if __name__=='__main__':
    profiles={v['seed']:v for v in map(json.loads,(raw/'carriers.jsonl').read_text().splitlines())}
    with gzip.open(here/'measurements.jsonl.gz') as f:
        rows=list(map(json.loads,f))
    results=[observe([a,b],profiles[a['seed']]) for a,b in zip(rows[::2],rows[1::2])]
    assert len(results)==429
    (here/'footprints.json').write_text(json.dumps(dict(prior=rollup(results[:413]),fresh=rollup(results[413:]),
                                                       records=results),separators=(',',':'))+'\n')
