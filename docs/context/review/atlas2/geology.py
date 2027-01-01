"""Atlas-2. Conservative spherical crust transport before relief and loading."""
import json
import os
import subprocess
from functools import cache, lru_cache
from hashlib import sha256
from pathlib import Path

import numpy as np
from scipy.sparse import csr_matrix
from sphere import xyz, dot, R
from worlds import SHAPE, N, KM, EARTH

HERE = Path(__file__).resolve().parent
RHO = EARTH['mantle'][1]
BETA = EARTH['water']/RHO
REFERENCE = EARTH['T0']*(1-EARTH['rho0']/RHO)
# One bounded transport interval. The legacy vectors have no time calibration.
DISTANCE = 30000.


# Historic controls are opened only by their explicit readers.
@cache
def _archive(name):
    if name == 'KEYS':
        return json.loads((HERE.parent/'provinces/keys.json').read_bytes())
    elif name == 'PINS':
        return json.loads((HERE.parent/'procedural/determinism.json').read_bytes())
    elif name == 'LINEAGE':
        return json.loads((HERE.parent/'procedural/lineage.json').read_bytes())
    raise AttributeError(name)


__getattr__ = _archive


def digest(a):
    return sha256(a.tobytes()).hexdigest()


@lru_cache(None)
def drivers(i,intervene=False):
    # Reuse only raw draws. No planar contact, support or final surface is read.
    KEYS = _archive('KEYS')
    script = """
    const {hook,kinematics,m}=require('../segmented/source.cjs');
    require('../procedural/axis.cjs')(hook,Number(process.argv[1]));
    const seed=hook.trial.worldSubSeedMap.macroGeographySeed;
    const {motion,digest}=kinematics(seed);
    console.log(JSON.stringify({seed,motion,digest,W:m.referenceBasinWaterInventory(seed,.2)}));
    """
    env = dict(os.environ, L_VOLATILITY='intervene' if intervene else '')
    raw = json.loads(subprocess.check_output(['node','-e',script,str(i)],cwd=HERE,env=env))
    cfg = KEYS[i]['causal']
    assert raw['seed']==cfg['macroSeed'] and raw['W']==cfg['inventory']
    return raw


def origin(d,i):
    KEYS = _archive('KEYS')
    LINEAGE = _archive('LINEAGE')
    PINS = _archive('PINS')
    seed = KEYS[i]['seed']
    pin = PINS[i]
    proof = json.loads((d/f'causal{seed}-stocks.json').read_bytes())['proof']
    with np.load(d/f'{seed}-origin.npz') as data:
        layer, parent, roots, slip, codes = (data[k] for k in ('layer','parent','roots','slip','codes'))
    assert proof==LINEAGE[i]['checks']
    assert pin['seed']==proof['seed']==seed
    assert digest(parent.astype('<i4'))==proof['parentHash']
    assert digest(parent.astype('<u2'))==pin['rawParentsSHA256']
    assert digest(layer.astype('<f8'))==pin['rawStocksSHA256']
    assert digest(slip.astype('<i4'))==proof['transfer']
    assert (np.bincount(slip.ravel(),minlength=N)==2).all()
    terminal = parent.copy()
    for _ in range(16):
        terminal = terminal[terminal]
    assert np.array_equal(terminal,roots) and np.array_equal(parent[roots],roots)
    assert np.array_equal(codes[roots],codes)
    parts = slip.reshape(N,2)
    q = (codes[parts]!='A1').mean(axis=1)
    # Bind lithology to the same precursor ledger as stock and addresses.
    pre = d/'causal-slip'/f'{seed}-input.json'
    source = json.loads(pre.read_bytes())
    assert source['seed']==seed and source['macroSeed']==pin['macro']
    assert np.array_equal(source['fractions'],q)
    return layer[parts].mean(axis=1),q,proof


def plates(p,motion):
    sites = np.array([a['seedPoint']['y']*256+a['seedPoint']['x'] for a in motion])
    seeds = p.xyz[sites]
    owners = (p.xyz @ seeds.T).argmax(axis=1)
    v = np.array([[a['motionVector'][k] for k in ('x','y')] for a in motion])
    tangent = p.east[sites]*v[:,0,None]+p.south[sites]*v[:,1,None]
    return owners,np.cross(seeds,tangent)


def face_axes(p):
    # For Euler motion u = a x r, integral of u.n ds equals a.(r1-r0)*R.
    # Recover both vertices in the chart of the first incident cell.
    i,side = np.nonzero(np.arange(N)[:,None]<p.neighbors)
    assert np.array_equal(i,p.i) and np.array_equal(p.neighbors[i,side],p.j)
    dx = np.array([1,-1,0,0])[side]
    dy = np.array([0,0,1,-1])[side]
    y,x = np.divmod(i,256)
    def end(t):
        return xyz(x+dx/2+dy*t,y+dy/2-dx*t)
    chord = end(.5)-end(-.5)
    sign = np.sign(dot(chord,np.cross(p.mid,p.normal)))
    assert np.all(sign)
    return R*chord*sign[:,None]


def transfer(p,axes,owners,omega,step=DISTANCE):
    a,b = omega[owners[p.i]],omega[owners[p.j]]
    # Positive normal gap means opening. Signed shear follows mid x normal.
    gap = dot(b-a,axes)/p.length
    shear = dot(np.cross(b-a,p.mid),np.cross(p.mid,p.normal))/np.linalg.norm(p.normal,axis=1)
    flux = .5*step*dot(a+b,axes)/p.area
    src = np.where(flux>=0,p.i,p.j)
    dst = np.where(flux>=0,p.j,p.i)
    out = np.bincount(src,abs(flux),minlength=N)
    if out.max()>=1:
        raise ValueError('crust transport CFL')
    ix = np.arange(N)
    matrix = csr_matrix((np.r_[abs(flux),1-out],(np.r_[dst,ix],np.r_[src,ix])),shape=(N,N))
    matrix.eliminate_zeros()
    strain = np.asarray(matrix.sum(axis=1)).ravel()-1
    # Solid plate rotations are nondivergent. Only contacts change thickness.
    local = -.5*step*np.bincount(np.r_[p.i,p.j],np.tile(gap*p.length,2),minlength=N)/p.area
    assert np.max(abs(strain-local))<1e-12
    assert np.max(abs(matrix.sum(axis=0).A1-1))<1e-14
    return matrix,strain,gap,shear,float(out.max())


def solve(free,W):
    if not np.isfinite(W) or W<0:
        raise ValueError('water inventory')
    low = float(free.min())
    high = float(free.max()+W)
    for _ in range(64):
        level = .5*(low+high)
        if np.maximum(level-free,0).mean() < W*(1-BETA):
            low = level
        else:
            high = level
    z = np.where(free>=level,free-level,(free-level)/(1-BETA))
    assert abs(np.maximum(-z,0).mean()-W)<1e-10
    return z,level


def build(p,d,i,*,intervene=False):
    KEYS = _archive('KEYS')
    raw = drivers(i,intervene)
    W = raw['W']['equivalentDepth']
    layers,core,proof = origin(d,i)
    owners,omega = plates(p,raw['motion'])
    matrix,strain,gap,shear,cfl = transfer(p,face_axes(p),owners,omega)
    compressed = matrix @ layers
    stock = np.asarray(proof['stocks'])
    error = abs(compressed.sum(axis=0)-stock)/np.maximum(stock,1)
    assert error.max()<1e-10 and compressed.min()>=0
    q = (matrix @ core)/(1+strain)
    assert q.min()>=-1e-14 and q.max()<=1+1e-14
    capacity = (compressed[:,::2]-compressed[:,1::2]/RHO).sum(axis=1)/(KM*(1+strain))
    bed = capacity-REFERENCE/KM
    uplift = capacity*strain
    z,level = solve(bed+uplift,W)
    active = owners[p.i]!=owners[p.j]
    report = dict(seed=KEYS[i]['seed'],W=W,levelV=level,
                  waterErrorV=float(np.maximum(-z,0).mean()-W),
                  source=proof['transfer'],motion=raw['digest'],stockError=float(error.max()),
                  contacts=int(active.sum()),opening=int((gap>0).sum()),closing=int((gap<0).sum()),
                  cfl=cfl,wet=int((z<=0).sum()),z=digest(z.astype('<f8')))
    data = dict(z=z,q=q.clip(0,1),bed=bed,uplift=uplift,owners=owners)
    return dict(report=report,**{k:v.reshape(SHAPE) for k,v in data.items()})
