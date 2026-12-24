"""Measured physical and sampled networks on a verified final-year state."""
from pathlib import Path
import sys
import json
import numpy as np
from lab5 import VERSION
from certified5 import frozen
from sensitivity5 import season_end
from simulation import save,emit,Planet,N,generate
from proof4 import fingerprint,read
from kinship import support
from tiles import surface
from sills import inspect,memberships,controls
from routes4 import solve


def endpoint_coverage(p,t,o,w):
    # The Atlas-4 coverage predicate accepts temperature at the *same instant*
    # as the two liquid stocks. Give it only these endpoint observations.
    endpoints=season_end(o,w)
    assert np.array_equal(w['minK'],np.tile(w['minK'][:4],(3,1)))
    assert np.array_equal(w['maxK'],np.tile(w['maxK'][:4],(3,1)))
    point=dict(open=o['open'],lake=o['lake'],temperature=np.tile(endpoints,(3,1)))
    cover=t.coverage(p,point)
    assert np.array_equal(t.operable,(o['open'][8:,t.parent[t.water]]>0)&
                                    (o['lake'][8:,t.parent[t.bank]]==0))
    return cover


def run(p,d,q,record):
    m,x,o,w,_=frozen(p,q,record)
    seed=m['seed']
    base=q/'network'/m['mode']
    base.mkdir(exist_ok=True,parents=True)
    physical=generate(p,d,seed)
    assert m['geology']==physical.proof and all(np.array_equal(x[k],v) for k,v in physical.fields.items())
    identity=support(p,physical)
    assert identity['z']==m['support'] and identity['source']==m['geology']['source']
    emit(base/f'{seed}-identity.json',identity)
    t=surface(p,x,o)
    cover=endpoint_coverage(p,t,o,w)
    test=controls(p,t)
    inventory,records,one,spread=inspect(p,t,memberships(identity))
    inventory.update(seed=seed,identity=record['id'],coverage=cover,controls=test,
                      sections=fingerprint(records),certificate=fingerprint(identity))
    emit(base/f'{seed}-cuts.json',inventory)
    emit(base/f'{seed}-sections.json',records)
    save(base/f'{seed}-ports.npz',pairs=t.portToken,wet=t.operable,area=t.area,
                     sea=t.oceanId,access=t.hinterland,km=t.coastDistance,slope=t.shoreSlope,
                     single=one,distributed=spread)
    out=dict(seed=seed,version=VERSION,mode=m['mode'],physical=record['id'],inventory=fingerprint(inventory),
             shores=cover['landfalls'],lateWet=cover['blockedByLake'],marine=cover['openCoast'],
             allSeas=inventory['components'],atlas=inventory['transects'])
    for name in ('linked','expanded'):
        result=solve(p,t,o,m,inventory,records,spread,name=='expanded',base)
        out[name]=result
        print(seed,name,result['ports'],result['routes'],result['score']['score'],flush=True)
    emit(base/f'{seed}-summary.json',out)
    return out


if __name__=='__main__':
    d,q=map(Path,sys.argv[1:3])
    p=Planet()
    for file in sys.argv[3:]:
        for row in read(Path(file)):
            run(p,d,q,row)
