"""Reopen the spatial ledger and perturb each actually split parent in isolation."""
import json
import sys
import gzip
from pathlib import Path
import numpy as np
from scipy.special import ndtr
from scipy.ndimage import label
from precursor import calibrate, HERE, KEYS, N, digest


def replay(folder,i,entry,pools):
    row=entry['checks']
    seed=row['seed']
    state=np.load(folder/f'{seed}-origin.npz')
    raw=gzip.decompress((HERE/f'{seed}.parents.gz').read_bytes())
    parent=np.frombuffer(raw,dtype='<u2').astype(int)
    assert np.array_equal(parent,state['parent'])
    roots=parent.copy()
    for _ in range(N.bit_length()):
        roots=roots[roots]
    assert np.array_equal(roots,state['roots'])
    def draws(tag):
        key=int(row['addresses'][tag],16)
        return np.random.Generator(np.random.PCG64(key)).normal(size=N)
    shared,local=draws('parent'),draws('local')
    codes=state['codes']
    parcels=state['slip']
    original=state['layer']
    def build(g):
        # Independent inverse-CDF reconstruction, using retained source codes.
        layer=np.zeros_like(original)
        for k,(library,weights) in pools.items():
            idx=np.flatnonzero(codes==k)
            p=ndtr((g[roots[idx]]+local[idx])/np.sqrt(2))
            weights=np.cumsum(weights)
            layer[idx]=library[np.searchsorted(weights/weights[-1],p)]
        return layer
    assert np.array_equal(build(shared),original)
    result=[]
    for proof in entry['split']:
        source=proof['origin']
        changed=shared.copy()
        changed[source]*=-1
        trial=build(changed)
        diff=(trial!=original).any(1)
        assert not diff[roots!=source].any()
        membership=roots[parcels]==source
        cut=np.flatnonzero(~membership.any(0))[0]
        ids,total=label(np.roll(membership,-cut,axis=1))
        ids=np.roll(ids,cut,axis=1)
        assert total==len(proof['areas'])
        area=np.bincount(ids.ravel())[1:]/2
        assert sorted(area.tolist())==sorted(proof['areas'])
        affected=np.bincount(ids[diff[parcels]],minlength=total+1)/2
        assert affected[0]==0
        # A bijective swap preserves the total inventory but violates placement.
        y,x,_,_=row['adjacent']
        fake=parcels.copy()
        fake[y,x:x+2]=fake[y,x:x+2][::-1]
        assert np.array_equal(np.bincount(fake.ravel()),np.bincount(parcels.ravel()))
        assert digest(fake.astype('<i4').tobytes())!=row['transfer']
        changed[source]*=-1
        assert np.array_equal(build(changed),original)
        result.append(dict(source=source,type=proof['code'],profiles=len(np.unique(original[roots==source],axis=0)),
                           pieceAreas=area.tolist(),changedArea=affected[1:].tolist(),outside=0,restored=True))
    return dict(seed=seed,macro=KEYS[i]['causal']['macroSeed'],swapDetected=True,split=result)


if __name__=='__main__':
    folder=Path(sys.argv[1])
    records=json.loads((HERE/'lineage.json').read_text())
    _,pools=calibrate(folder)
    rows=[replay(folder,i,entry,pools) for i,entry in enumerate(records)]
    assert any(all(s['changedArea']) for r in rows for s in r['split'] if s['type']!='A1')
    print(json.dumps(rows,indent=1))
