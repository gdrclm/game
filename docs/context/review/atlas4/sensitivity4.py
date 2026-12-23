"""Check the first naturally localized saddle without using sampling or acceptance as inputs."""
import json
import sys
from pathlib import Path
from settings import HOLDOUT
from proof4 import read, Planet, fingerprint
from seeds import birth, inputs
from crust import form
from kinship import support


def inspect(p,d,y,seed):
    state=birth(p,d,seed)
    data=inputs(seed)
    observed=read(y/'joint'/f'{seed}-identity.json')
    settings=[('observed',k) for k in (1,2,4,8)]+[('rigid',1),('still',1)]
    samples=[]
    for mode,n in settings:
        estate=form(p,data,state,mode=mode,steps=n)
        rec=support(p,estate)
        if mode=='observed' and n==1:
            assert rec==observed
        assert estate.proof['source']==observed['source']
        assert estate.proof['W']==data['W']['equivalentDepth']
        assert max(estate.proof['error'],estate.proof['maxRootError'],abs(estate.proof['waterErrorV']))<1e-9
        b=[r for r in rec['B'] if r['formerWater'] and r['localMerger']]
        if mode!='observed':
            assert not b and not rec['mountains']
        lookup={k['anchor']:k for k in rec['islands']}
        pairs=[]
        for r in b:
            sizes=[lookup[k]['cells'] for k in r['anchors']]
            match=all(v>=7 for v in sizes)
            assert match==r['largeParents']
            weights=[lookup[k]['contributions'][str(r['root'])] for k in r['anchors']]
            assert all(0<w<=1+1e-12 for w in weights)
            pairs.append(dict(root=r['root'],anchors=r['anchors'],sizes=sizes,weights=weights,
                              gate=r['gate'],sill=r['measuredSillKm'],change=r['freeDeltaKm'],lengthKm=r['lengthKm']))
        samples.append(dict(mode=mode,steps=n,source=estate.proof['source'],surface=rec['z'],
                 peakError=max(estate.proof['error'],estate.proof['maxRootError'],abs(estate.proof['waterErrorV'])),
                 continents=len(rec['continents']),islands=len(rec['islands']),ranges=len(rec['mountains']),
                 A=len(rec['A']),distinguished=[q['id'] for q in rec['A'] if q['distinguished'] and not q['rigidAlsoWet']],
                 B=len(rec['B']),local=pairs))
    assert support(p,form(p,data,state))==observed
    return dict(seed=seed,identity=fingerprint(observed),cases=samples,restored=True)


if __name__=='__main__':
    d,y=map(Path,sys.argv[1:3])
    p=Planet()
    print(json.dumps([inspect(p,d,y,int(key)) for key in sys.argv[3:]],indent=1,allow_nan=False))
