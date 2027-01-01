"""World input without outcome lookup, UI or generation of a prior world."""
import json
import subprocess
from functools import lru_cache
from hashlib import sha256
from pathlib import Path

from settings import HERE, VERSION
import numpy as np
from scipy.sparse import csr_matrix, diags
from scipy.sparse.linalg import expm_multiply
from scipy.ndimage import gaussian_filter
from scipy.special import ndtr
from sphere import N
from pin import digest
from precursor import calibrate, VERSION as ADDRESS


@lru_cache(None)
def inputs(seed):
    if type(seed) is not int or not 0 <= seed <= 0xffffffff:
        raise ValueError('uint32 seed required')
    a = json.loads(subprocess.check_output(['node', HERE/'core.cjs', str(seed)]))
    assert a['seed'] == seed and a['version'] == VERSION and len(a['streams']) == 14
    assert a['macroSeed'] == a['streams']['macroGeographySeed']
    return a


@lru_cache(None)
def calibration(directory):
    # CRUST1 archive integrity checked by spatial.read. No map coordinates returned.
    return calibrate(Path(directory))


def rng(macro, tag):
    code = sha256(f'{ADDRESS}/{macro}/{tag}'.encode()).hexdigest()
    return np.random.Generator(np.random.PCG64(int(code, 16)))


def inventory(macro, scale, pools):
    """Exactly L's *unordered* finite stock for pairing with Atlas-3. No slip or tests."""
    random = lambda name: rng(macro, name)
    sigma = scale/2
    r = int(4*sigma+.5)
    noise = random('nucleation').normal(size=(128+2*r, 256))
    ker = np.exp(-.5*(np.arange(-r, r+1)/sigma)**2)
    field = gaussian_filter(noise, sigma, mode='wrap')[r:r+128]
    field /= ((ker/ker.sum())**2).sum()
    weights = np.array([w.sum() for _, w in pools.values()])
    ocean = (ndtr(field) < weights[0]/weights.sum()).ravel()
    u = np.where(ocean, -field.ravel(), field.ravel())
    head = np.arange(N)
    y, x = np.divmod(head, 256)
    for dy, dx in ((0,-1), (0,1), (-1,0), (1,0)):
        v = (y+dy).clip(0,127)*256+(x+dx)%256
        ok = (ocean == ocean[v]) & (u[v] > u[head])
        head[ok] = v[ok]
    while np.any(head != head[head]):
        head = head[head]
    types = np.array(list(pools)[1:])
    code = random('lithology').choice(types, N, p=weights[1:]/weights[1:].sum())
    code[ocean] = 'A1'
    code = code[head]
    draw = ndtr((random('parent').normal(size=N)[head]+random('local').normal(size=N))/np.sqrt(2))
    slots = np.empty((N,12))
    for k,(values,w) in pools.items():
        at = code == k
        slots[at] = values[np.searchsorted(np.cumsum(w)/np.cumsum(w)[-1], draw[at])]
    # This is the only interface. Even the original order of identical samples is lost.
    return [(slots[at][np.lexsort((*slots[at].T, code[at], slots[at,::2].sum(1)))])
            for at in (code == 'A1', code != 'A1')]


def birth(p, directory, seed):
    """Spherical material forest. Distinct from stock sampling and plate motion."""
    return birth_from_stock(p, seed, *calibration(directory))


def birth_from_stock(p, seed, scale, pools):
    """The same physical owner with an already extracted, unordered calibration."""
    macro = inputs(seed)['macroSeed']
    library = inventory(macro, scale, pools)
    def draw(k):
        return rng(macro, k).normal(size=N)
    lap = csr_matrix((p.length/p.distance, (p.i,p.j)), shape=(N,N))
    lap += lap.T
    lap = lap-diags(lap.sum(1).A1)
    assert np.max(abs(lap@np.ones(N))) < 1e-13
    field = expm_multiply(lap*(scale**2/8), draw('nucleation'))
    ocean = np.zeros(N,bool)
    ocean[field.argsort(kind='stable')[:len(library[0])]] = True
    potential = np.where(ocean,-field,field)
    ix = np.arange(N)
    parent = ix.copy()
    for v in p.neighbors.T:
        move = (ocean == ocean[v]) & (potential[v] > potential[parent])
        parent[move] = v[move]
    roots = parent.copy()
    while np.any(roots[roots] != roots):
        roots = roots[roots]
    assert np.all((parent == ix) | (potential[parent] > potential))
    assert np.all((parent == ix) | (p.neighbors == parent[:,None]).any(axis=1))
    rank = draw('parent')[roots]+draw('local')
    a = np.empty((N,12))
    for stock,mask in zip(library,(ocean,~ocean),strict=True):
        ids = ix[mask]
        a[ids[rank[ids].argsort(kind='stable')]] = stock
    assert np.isfinite(a).all() and a.min() >= 0 and np.array_equal(a[:,::2]==0,a[:,1::2]==0)
    return a,(~ocean).astype(float),parent,roots,field


def compare(d):
    # Tests alone load the historical experiment and data.
    from settings import ROOTS
    from heritage import birth as historical
    from geology import drivers, KEYS
    from sphere import Planet
    p = Planet()
    records = []
    for i,seed in enumerate(ROOTS):
        new = birth(p,d,seed)
        old = historical(p,d,i)
        assert all(np.array_equal(a,b) for a,b in zip(new,old,strict=True))
        src = inputs(seed)
        raw = drivers(i)
        assert src['W'] == raw['W'] and src['motion'] == raw['motion']
        controls = json.loads((d/f'causal-slip/i/{seed}-natural.json').read_bytes())
        assert src['wind'] == controls['fields']['prevailingWindField']
        assert src['streams'] == controls['streams'] and src['axes'] == controls['axes']
        assert src['profileHash'] == KEYS[i]['causal']['profile']
        records.append(dict(seed=seed,W=src['W'],streams=src['streamHash'],profile=src['profileHash'],
                            windSeed=src['windSeed'],plates=len(src['motion']),forest=digest(*new)))
    for bad in (None,True,1.5,-1,2**32):
        try:
            inputs(bad)
        except ValueError:
            continue
        raise AssertionError(bad)
    return records


if __name__ == '__main__':
    import sys
    print(json.dumps(compare(Path(sys.argv[1])),indent=1,allow_nan=False))
