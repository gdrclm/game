"""Retain the actual mountain and volcanic addresses used by terrain4.structural."""
import sys
import json
from pathlib import Path
import numpy as np
from route_state import cases, bind, Planet, read, fingerprint
from environment_join import put


def groups(x,m,kin):
    mountains={}
    feeds={}
    for v in kin['mountains']:
        cells=v['cells']
        if (v['id'] in mountains or len(set(cells))!=len(cells) or v['peak'] not in cells
            or min(cells)<0 or max(cells)>=len(x['z'])):
            raise ValueError('missing or duplicate mountain support')
        mountains[v['id']]=sorted(cells)
    covered=np.zeros_like(x['z'],dtype=bool)
    for v in m['centres']:
        cells=np.flatnonzero(x['feedZone']==x['feedZone'][v['peak']])
        if (v['id'] in feeds or covered[cells].any() or len(cells)!=v['count'] or
            not np.all(x['meltDebit'][cells]>0)):
            raise ValueError('incompatible melt support')
        covered[cells]=True
        feeds[v['id']]=cells.tolist()
    if not np.array_equal(covered,x['meltDebit']>0):
        raise ValueError('missing feed')
    return dict(mountainSystems=mountains,volcanicZones=feeds)


def one(out,p,i):
    return measured(out,p,i,cases()[i][0])


def measured(out,p,i,source):
    (row,env,_,_),_,_=source
    m,x,*_=bind(p,out,row)
    kin=read(out/f"{m['seed']}-kinship.json")
    assert fingerprint(kin)==env['certificate']['kinship']
    assert m['origin']==env['certificate']['stone']
    g=groups(x,m,kin)
    source=dict(i=i,seed=m['seed'],stone=m['origin'],origin=row['origin'],kinship=fingerprint(kin),
                coordinates=env['coordinates'],mesh=m['mesh'])
    path=out/row['mode']/'bound'/f"{m['seed']}-footprints.json"
    count={k:dict(records=len(v),cells=sum(map(len,v.values()))) for k,v in g.items()}
    return dict(**source,count=count,sha=put(path,dict(**source,groups=g)))


if __name__=='__main__':
    p=Planet()
    print(json.dumps([one(Path(sys.argv[1]),p,int(i))for i in sys.argv[2:]],indent=1,allow_nan=False))
