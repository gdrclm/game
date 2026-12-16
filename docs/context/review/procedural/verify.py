"""Reopen the parcel ledger independently of the generator and geometry adapter."""
import json
import sys
from pathlib import Path
import numpy as np
from scipy import ndimage as nd
from precursor import KEYS, N, digest


def verify(folder, index):
    seed = KEYS[index]['seed']
    data = np.load(folder/f'{seed}-origin.npz')
    receipt = json.loads((folder/f'causal{seed}-stocks.json').read_text())
    proof = receipt['proof']
    parent = data['parent']
    assert digest(parent.astype('<i4').tobytes()) == proof['parentHash']
    y,x = np.divmod(np.arange(N),256)
    py,px = np.divmod(parent,256)
    assert np.all(abs(y-py) + np.minimum(abs(x-px),256-abs(x-px)) <= 1)
    roots = parent.copy()
    for _ in range(N.bit_length()):
        roots = roots[roots]
    assert np.array_equal(parent[roots],roots) and np.array_equal(roots,data['roots'])
    assert np.array_equal(data['codes'][roots],data['codes'])
    layer = data['layer']
    assert np.all(layer >= 0) and np.all(layer[:,::2].sum(1) > 0)
    assert np.array_equal(layer[:,::2] == 0,layer[:,1::2] == 0)
    # Every material unit is split into two halves. Validate the destination
    # against the kinematic event as well as the per-origin mass identity.
    parcel = data['slip']
    start, width, distance = proof['slip']
    row,col = np.indices(parcel.shape)
    shift = np.where((row >= start)&(row < start+width),int(distance*2),0)
    expected = row*256 + ((col-shift)%512)//2
    assert np.array_equal(parcel,expected)
    assert digest(parcel.astype('<i4').tobytes()) == proof['transfer']
    assert np.array_equal(np.bincount(parcel.ravel()),np.full(N,2))
    before = np.zeros_like(layer)
    after = np.zeros_like(layer)
    np.add.at(before,roots,layer)
    np.add.at(after,roots[parcel],layer[parcel]/2)
    error = np.max(abs(before-after)/np.maximum(before,1))
    assert error < 1e-10
    # No parent can be split merely by cutting the display at its horizontal edge.
    witnesses = []
    for owner, n in proof['split']:
        original = (roots == owner).reshape(128,256)
        moved = roots[parcel] == owner
        cut = np.flatnonzero(~(original | moved.reshape(128,256,2).any(2)).any(0))
        assert len(cut)
        assert nd.label(np.roll(original,-cut[0],axis=1))[1] == 1
        components, count = nd.label(np.roll(moved,-2*cut[0],axis=1))
        assert n == count
        witnesses.append(dict(origin=owner, code=str(data['codes'][owner]),
                              areas=(np.bincount(components.ravel())[1:]/2).tolist()))
    assert witnesses
    # Negative cases: distinct reservoirs touch, a one-record splice preserves
    # dimensions but violates inventory. Changing all names preserves kinship.
    a,b,u,v = proof['adjacent']
    assert roots[parcel[a,b]] == u and roots[parcel[a,b+1]] == v and u != v
    forged = parcel.copy()
    forged[a,b] = forged[a,b+1]
    assert np.any(np.bincount(forged.ravel(),minlength=N)!=2)
    labels = N-1-roots
    assert np.array_equal(labels[parcel][:,::2] == labels[parcel][:,1::2],
                          roots[parcel][:,::2] == roots[parcel][:,1::2])
    for kind in ('base','slip'):
        path = folder/f'causal-{kind}'/f'{seed}-registry.json'
        raw = path.read_bytes()
        assert digest(raw) == receipt['results'][kind]['root']['registry']
        src = json.loads(raw)
        assert np.array_equal(data[kind].ravel(), [p[1] for p in src['pieces']])
        assert all(w == [[2*j,.5],[2*j+1,.5]] for j,w in enumerate(src['cells']))
        assert np.array_equal(layer,[src['profiles'][str(j)][1] for j in range(N)])
        actual = np.asarray([p[2]=='core' for p in src['pieces']])
        assert np.array_equal(actual,data['codes'][data[kind]].ravel()!='A1')
    return dict(seed=seed, perOriginError=error, split=witnesses, checks=proof)


if __name__ == '__main__':
    print(json.dumps([verify(Path(sys.argv[1]),i) for i in range(4)],indent=1))
