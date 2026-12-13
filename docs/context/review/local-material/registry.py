"""Reopen G's exact intersections and layer pairs. No plate labels or world selection."""
import sys
import json
from pathlib import Path
import numpy as np
from hashlib import sha256

ROOT=Path(__file__).resolve().parent
G=ROOT.parent/'bounded'
sys.path.insert(0,str(G))
from native import generate
from source import b,S,catalog,project

def read(path):
    return json.loads(path.read_text())

def main(folder,dest):
    dest.mkdir(exist_ok=True,parents=True)
    db=catalog(folder)
    summary=[]
    for base,row,geo in zip(read(G/'results.json')['rows'],read(G/'native/results.json')['rows'],
                            read(G.parent/'earth/results.json')['rows'],strict=True):
        seed=base['seed']
        print('registry',seed,flush=True)
        assert seed==row['seed']==geo['seed']
        p,r,info=generate(base['key'],db)
        assert all(row[k]==v for k,v in info.items())
        g,layers,x,f,_=project(p,r,db,(256,128,S))
        assert b.digest(g['witnesses'])==row['metrics']['weights']
        assert b.digest(layers.tolist())==row['metrics']['layerHash']
        ids=sorted(set(i for i,_,_ in r))
        profiles={i:[str(db['typ'][i]),db['pair'][i].reshape(12).tolist()] for i in ids}
        pieces=[[part.source,*rec,sha256(part.polygon.wkb).hexdigest()] for part,rec in zip(p,r,strict=True)]
        cells=[[] for _ in x]
        for c,i,a in g['witnesses']:
            cells[c].append([i,a])
        src=dict(version='local-registry-lab-v1',seed=seed,source=info['hash'],
                 owners=[o['key'] for o in row['origins']],pieces=pieces,profiles=profiles,cells=cells)
        raw=json.dumps(src,separators=(',',':'),allow_nan=False).encode()
        (dest/f'{seed}-registry.json').write_bytes(raw)
        state=dict(seed=seed,macroSeed=geo['macroSeed'],inventory=base['inventory'],
                   columns=np.c_[x[:,0],x[:,1]/x[:,0]].tolist(),fractions=f.tolist(),width=256,height=128)
        (dest/f'{seed}-input.json').write_text(json.dumps(state,allow_nan=False))
        summary.append(dict(seed=seed,source=info['hash'],registry=sha256(raw).hexdigest(),
                     owners=len(info['origins']),pieces=len(p),witnesses=len(g['witnesses']),
                     profiles=len(ids),zeroSediment=int((layers[:,1:6:2].sum(1)==0).sum())))
    (dest/'registry.json').write_text(json.dumps(summary,indent=1)+'\n')

if __name__=='__main__':
    main(*map(Path,sys.argv[1:]))
