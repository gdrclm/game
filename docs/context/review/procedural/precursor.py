"""L1. Generate reservoirs before modern plate motion, water and admission."""
from functools import cache
import json
import sys
from pathlib import Path
from hashlib import sha256
import numpy as np
from scipy import ndimage as nd
from scipy.special import ndtr
import shapely as sh

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent/'bodies'))
import spatial as s


SIZE = 128, 256
N = 128*256
S = np.sqrt(4*np.pi*s.R**2/N)/s.STEP
VERSION = 'macro.proceduralAncestry.labV1'


# Historic controls are opened only by their explicit readers.
@cache
def _archive(name):
    if name == 'KEYS':
        return json.loads((HERE.parent/'provinces/keys.json').read_text())
    raise AttributeError(name)


__getattr__ = _archive


def dump(obj):
    return json.dumps(obj, separators=(',', ':'), allow_nan=False).encode()


def digest(raw):
    return sha256(raw).hexdigest()


def calibrate(folder):
    typ = s.read(folder, 'crust1.0-addon.tar.gz', 'CNtype1-1.txt', str).reshape(180, 360)
    thickness = -np.diff(s.read(folder, 'crust1.0.tar.gz', 'crust1.bnds')[:, 2:], axis=1)
    masses = thickness*s.read(folder, 'crust1.0.tar.gz', 'crust1.rho')[:, 2:8]
    columns = np.stack((thickness, masses), axis=-1).reshape(-1, 12)
    w = np.broadcast_to(np.cos(np.deg2rad(89.5-np.arange(180)))[:, None], typ.shape)
    core = np.isin(typ, s.QUIET[1:])
    # A single spatial statistic in equal meridional steps, no input contours.
    centered = core - np.average(core, weights=w)
    variance = np.average(centered**2, weights=w)
    for lag in range(1, 180):
        corr = np.average(centered[lag:]*centered[:-lag], weights=np.sqrt(w[lag:]*w[:-lag]))/variance
        if corr <= np.exp(-1):
            break
    # Collapse identical layer vectors, discarding the geographic index.
    pools = {}
    for code in s.QUIET:
        mask = (typ == code).ravel()
        profiles, inv = np.unique(columns[mask], axis=0, return_inverse=True)
        weights = np.bincount(inv.ravel(), weights=w.ravel()[mask])
        order = np.argsort(profiles[:, ::2].sum(1), kind='stable')
        pools[code] = profiles[order], weights[order]
    return lag/S, pools


def generate(folder, i):
    KEYS = _archive('KEYS')
    cfg = KEYS[i]['causal']
    scale, pools = calibrate(folder)
    addresses = {}
    def rng(tag):
        address = f"{VERSION}/{cfg['macroSeed']}/{tag}"
        addresses[tag] = digest(address.encode())
        return np.random.Generator(np.random.PCG64(int(addresses[tag], 16)))

    # Unit variance Gaussian on a cylinder. Padded y avoids boundary amplification.
    sigma = scale/2
    radius = int(4*sigma + .5)
    noise = rng('nucleation').normal(size=(128+2*radius, 256))
    kernel = np.exp(-.5*(np.arange(-radius, radius+1)/sigma)**2)
    field = nd.gaussian_filter(noise, sigma, mode='wrap')[radius:radius+128]
    field /= ((kernel/kernel.sum())**2).sum()
    weights = np.array([w.sum() for _, w in pools.values()])
    ocean = ndtr(field) < weights[0]/weights.sum()
    # Resolve downhill inheritance in potential order. A parent has to have
    # supplied the local material, including its type and shared quantile.
    potential = np.where(ocean, -field, field).ravel()
    parent = np.arange(N)
    rows, cols = np.indices(SIZE)
    for dy, dx in ((0,-1), (0,1), (-1,0), (1,0)):
        y = (rows+dy).clip(0,127)
        x = (cols+dx)%256
        neighbor = (y*256+x).ravel()
        reachable = (ocean.ravel() == ocean.ravel()[neighbor])
        take = reachable & (potential[neighbor] > potential[parent])
        parent[take] = neighbor[take]
    roots = parent.copy()
    while np.any(roots != roots[roots]):
        roots = roots[roots]
    codes = np.array(s.QUIET[1:])[rng('lithology').choice(5,N,p=weights[1:]/weights[1:].sum())]
    codes[ocean.ravel()] = 'A1'
    codes = codes[roots]
    shared, local = rng('parent').normal(size=N), rng('local').normal(size=N)

    def stock(shared):
        u = ndtr((shared[roots]+local)/np.sqrt(2))
        a = np.empty((N,12))
        for code, (profiles, weights) in pools.items():
            mask = codes == code
            cumulative = np.cumsum(weights)
            a[mask] = profiles[np.searchsorted(cumulative/cumulative[-1], u[mask])]
        return a

    layer = stock(shared)
    assert np.isfinite(layer).all() and (layer >= 0).all()
    assert np.array_equal(layer[:,::2] == 0, layer[:,1::2] == 0)
    # One independent kinematic slip experiment. No motion derived from land.
    band = round(scale)
    start = int(rng('shearLocation').integers(1, 128-band))
    direction = int(rng('shearDirection').choice([-1, 1]))
    shift = direction*(2*int(scale/2)+1)
    base = np.repeat(np.arange(N).reshape(SIZE), 2, axis=1)
    moved = base.copy()
    strip = slice(start, start+band)
    moved[strip] = np.roll(base[strip], shift, axis=1)
    restored = moved.copy()
    restored[strip] = np.roll(moved[strip], -shift, axis=1)
    assert np.array_equal(restored, base)
    assert np.all(np.bincount(moved.ravel(), minlength=N) == 2)
    old = layer.sum(0)
    mixed = layer[moved.reshape(N,2)].mean(1)
    errors = abs(mixed.sum(0)-old)/np.maximum(old,1)
    assert errors.max() < 1e-10
    # Local intervention on the most extensive continental source, before transfer.
    ancestry = roots[moved]
    candidates = np.bincount(ancestry[~ocean.ravel()[moved]], minlength=N)
    source = int(candidates.argmax())
    perturb = shared.copy()
    perturb[source] *= -1
    trial = stock(perturb)
    changed = np.any(trial != layer, axis=1)
    assert changed.any() and np.all(roots[changed] == source)
    destinations = np.any(ancestry.reshape(N,2) == source, axis=1)
    altered = np.any(trial[moved.reshape(N,2)].mean(1) != mixed, axis=1)
    assert altered.any() and not np.any(altered & ~destinations)
    assert np.array_equal(stock(shared), layer)
    assert len(set(addresses.values())) == len(addresses)
    # Count 4-connected components with the same periodicity as the source.
    def pieces(mask):
        labels, n = nd.label(mask)
        remap = np.arange(n+1)
        merges = 0
        for a,b in zip(labels[:,0].copy(),labels[:,-1].copy()):
            if not (a and b):
                continue
            a, b = remap[a], remap[b]
            if a != b:
                remap[remap == b] = a
                merges += 1
        return n-merges
    split = []
    for root in np.unique(ancestry):
        n = pieces(ancestry == root)
        if n>1:
            split.append([int(root),n])
    two = ancestry.reshape(N,2)
    merging = np.flatnonzero(two[:,0] != two[:,1])
    neighbors = np.argwhere(ancestry[:,1:] != ancestry[:,:-1])
    assert len(neighbors) and len(merging)
    y,x = map(int,neighbors[0])
    assert ancestry[y,x] != ancestry[y,x+1]
    # Position is the immutable parcel ID within this realization.
    witness = int(merging[0])
    parents = moved.reshape(N,2)[witness]
    mass = layer[parents,1::2].sum(1)
    proof = dict(seed=KEYS[i]['seed'], addresses=addresses, scale=scale,
        coreProbability=1-weights[0]/weights.sum(), parentHash=digest(parent.astype('<i4').tobytes()),
        reservoirs=len(np.unique(roots)), coreReservoirs=len(np.unique(roots[~ocean.ravel()])),
        stocks=old.tolist(), relativeErrors=errors.tolist(), split=split,
        mixingCells=len(merging), slip=[start,band,shift/2], adjacent=[y,x,*ancestry[y,x:x+2].tolist()],
        example=dict(cell=witness, parcels=parents.tolist(), roots=roots[parents].tolist(),
                     area=[.5,.5], mass=(mass/mass.sum()).tolist()),
        intervention=dict(root=source, sourceChanges=int(changed.sum()), destinationChanges=int(altered.sum())),
        restored=digest(restored.astype('<i4').tobytes()), transfer=digest(moved.astype('<i4').tobytes()))
    return dict(parent=parent,roots=roots,codes=codes,layer=layer,base=base,slip=moved), proof


def polygons():
    row, col = np.indices((128,512))
    x, y = (col.ravel()/2-128)*S, (64-row.ravel())*S
    return sh.box(x,y-S,x+S/2,y)


def build(folder, i):
    KEYS = _archive('KEYS')
    seed = KEYS[i]['seed']
    cfg = KEYS[i]['causal']
    state, proof = generate(folder,i)
    np.savez_compressed(folder/f'{seed}-origin.npz', **state)
    layer, roots, codes = (state[k] for k in ('layer','roots','codes'))
    prefix = f'L/{seed}'
    owners = [prefix+'/'+str(i) for i in np.unique(roots[codes!='A1'])]
    profiles = {i:[str(c),layer[i].tolist()] for i,c in enumerate(codes)}
    results = {}
    for kind in ('base','slip'):
        dest = folder/('causal-'+kind)
        for sub in ('i','j'):
            (dest/sub).mkdir(exist_ok=True,parents=True)
        ids = state[kind].ravel()
        parts = []
        for j,poly in zip(ids,polygons(),strict=True):
            owner = prefix+'/'+str(roots[j]) if codes[j]!='A1' else prefix+'/A1'
            role = 'core' if codes[j]!='A1' else 'background'
            parts.append([owner,int(j),role,None,digest(poly.wkb)])
        source = digest(dump([VERSION,proof['parentHash'],parts,profiles]))
        raw = dump(dict(version='local-registry-lab-v1',seed=seed,owners=owners,source=source,
                        profiles=profiles,pieces=parts,cells=[[[2*j,.5],[2*j+1,.5]] for j in range(N)]))
        root = dict(seed=seed,source=source,registry=digest(raw),owners=len(owners),
                    pieces=len(ids),profiles=N,witnesses=len(ids))
        t = layer[ids].reshape(N,2,6,2).sum(2).mean(1)
        data = dict(seed=seed,macroSeed=cfg['macroSeed'],inventory=cfg['inventory'],
                    columns=np.column_stack([t[:,0],t[:,1]/t[:,0]]).tolist(),
                    fractions=(codes[ids]!='A1').reshape(N,2).mean(1).tolist(),width=256,height=128)
        for name, payload in [('input',dump(data)),('root',dump(root)),('registry',raw)]:
            (dest/f'{seed}-{name}.json').write_bytes(payload)
        results[kind] = dict(root=root)
    (folder/f'causal{seed}-stocks.json').write_bytes(dump(dict(proof=proof,results=results)))
    print(seed,proof['scale'],proof['coreProbability'],proof['reservoirs'],len(proof['split']),proof['mixingCells'])


if __name__ == '__main__':
    build(Path(sys.argv[1]), int(sys.argv[2]))
