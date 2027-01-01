"""Portable initial stock. Only the coordinate-free sufficient statistics of precursor.calibrate."""
from hashlib import sha256
from pathlib import Path
import sys
import numpy as np
from seeds import calibration, birth_from_stock
from proof4 import read,unpack
from ledger5 import content
from simulation import save,emit

DATA=Path(__file__).parent/'calibration'
NAME='quiet-columns'


def collect(directory,destination):
    """Archive preparation, never called during generation."""
    scale,pools=calibration(directory)
    table={'scale':np.array([scale])}
    for j,(columns,w) in enumerate(pools.values()):
        table[f'profiles{j}']=columns
        table[f'weights{j}']=w
    save(destination/(NAME+'.npz'),**table)
    sources={x:sha256((directory/x).read_bytes()).hexdigest()
             for x in ('crust1.0.tar.gz','crust1.0-addon.tar.gz')}
    emit(destination/(NAME+'.json'),dict(hash=content(table),codes=list(pools),source=sources,
        method='procedural/precursor.py:calibrate',owner='atlas4/seeds.py:inventory'))
    value,material=certified(destination)
    assert value==scale and list(material)==list(pools)
    for k,data in material.items():
        assert all(np.array_equal(a,b) for a,b in zip(data,pools[k],strict=True))


def certified(base=DATA):
    info=read(base/(NAME+'.json'))
    table=unpack(base/(NAME+'.npz'))
    if content(table)!=info['hash'] or info['codes']!=['A1','D-','G1','G2','H1','I1']:
        raise ValueError('incompatible material calibration')
    scale=table.pop('scale')
    assert scale.shape==(1,) and scale[0]>0 and np.isfinite(scale[0])
    pools={}
    for j,k in enumerate(info['codes']):
        a,w=table.pop(f'profiles{j}'),table.pop(f'weights{j}')
        assert a.shape==(w.size,12) and w.ndim==1 and np.isfinite(w).all() and (w>0).all()
        assert np.isfinite(a).all() and (a>=0).all() and np.array_equal(a[:,::2]==0,a[:,1::2]==0)
        pools[k]=a,w
    assert not table
    return float(scale[0]),pools


def source(p,seed):
    return birth_from_stock(p,seed,*certified())


if __name__=='__main__':
    directory,destination=map(Path,sys.argv[1:])
    collect(directory,destination)
