"""Immutable access to the retained physical and climatic owners. No generation or observer replay."""
from functools import cache
import numpy as np
from join5 import HOME,EVIDENCE,ALL,read,fingerprint
from certified5 import frozen
from replay5 import receipt


# Historic controls are opened only by their explicit readers.
@cache
def _archive(name):
    if name == 'CONFIRMED':
        return {r['seed']:r['certificate'] for r in read(HOME/'evidence'/'ten.json')}
    raise AttributeError(name)


__getattr__ = _archive


def snapshot(p,q,seed,*,tick=False):
    from join5 import REPEATS
    CONFIRMED = _archive('CONFIRMED')
    proof=REPEATS.get(seed) or read(EVIDENCE/f'{seed}.json')[0]
    certificate=CONFIRMED[seed]
    if proof['id']!=certificate['origin'] or proof['mode']!='cosine-1' or seed!=proof['seed']:
        raise ValueError('incompatible physical source')
    m,x,o,w,_=frozen(p,q,proof)
    if not tick:
        return m,x,o,w
    root=(q/'repeat' if seed in REPEATS else q)/m['mode']
    info,ledger=receipt(root/str(seed),m,o,w,pinned=certificate['ledger'])
    clock=ledger['tick']
    if clock.shape!=(4*m['steps'],6,len(x['z'])//8) or clock.dtype!=np.uint8:
        raise ValueError('missing final year chronology')
    return m,x,o,w,clock


def active(clock,water):
    """Same moment, single support. Input may also contain a subset of sorted steps."""
    if water.dtype!=bool or clock.dtype!=np.uint8 or clock.ndim!=3 or clock.shape[1:]!=(6,len(water)//8):
        raise ValueError('incompatible clock')
    lake,liquid=[np.unpackbits(clock[:,j],axis=1,bitorder='little').astype(bool) for j in (1,2)]
    if (lake&water).any() or (liquid&~water).any():
        raise ValueError('broken surface reference')
    return np.where(water,liquid,~lake)
