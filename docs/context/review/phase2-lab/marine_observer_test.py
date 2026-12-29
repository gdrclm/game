"""Exercise every time slice of the last-year observer before a physical run."""
from types import SimpleNamespace
from unittest.mock import patch
import numpy as np
from marine_column import PartitionWitness,PARTS,VERSION,check,policy
from air_record import Witness,BLOCKS,N,content


def run(n):
    w=PartitionWitness()
    w.last=8*n
    w.n=n
    w.clock=SimpleNamespace(number=8*n)
    w.storage={name:np.zeros((4*BLOCKS,N)) for name in PARTS}
    q=np.ones((128,256))
    w.driver=SimpleNamespace(pivots=[(SimpleNamespace(capacity=q*(j+10)),q*.25) for j in range(4)],
            cache={j:np.array([[2.,2.],[j+14.,j+14.],[.25,.25]]) for j in range(n)},
            lookup=np.zeros_like(q,dtype=int))
    def after(owner,s):
        owner.last=owner.clock.number
    total=np.zeros((4,BLOCKS))
    vapor=np.zeros_like(total)
    # This fixture skips the main reservoir ledger and feeds the same measured post-step values twice.
    with patch.object(Witness,'record',after):
        for j in range(4*n):
            w.clock.number+=1
            r,t=divmod(j,n)
            capacity=(10,14+t,12,14+n-1-t)[r]
            s=SimpleNamespace(vapor=.125*q*capacity,upper=.25*q*capacity)
            w.record(s)
            w.record(s)
            for k in range(t*BLOCKS,(t+1)*BLOCKS):
                total[r,k//n]+=capacity
                vapor[r,k//n]+=capacity*.375
    parts={name:(v/n).reshape(4,BLOCKS,N) for name,v in w.storage.items()}
    for key,ratio in zip(PARTS,(.125,.25,.25,.75),strict=True):
        assert np.all(parts[key]==(total*ratio/n)[:,:,None])
    atm=dict(capacityKgM2=total[:,:,None]/n,vapourKgM2=vapor[:,:,None]/n)
    m=dict(version=VERSION,mode='coupled-2-16-1-ticks',forcing=dict(exchange=policy('coupled')),columnFields=content(parts))
    check(m,parts,atm)
    for k in PARTS:
        parts[k][3,8,0]+=1.
        try:
            check({**m,'columnFields':content(parts)},parts,atm)
        except ValueError:
            pass
        else:
            raise RuntimeError(k)
        parts[k][3,8,0]-=1.
    print('observer',n,4*n,BLOCKS*4,'negative',len(PARTS))


if __name__=='__main__':
    run(9)
    run(13)
