"""Lossless step clock. Onsets crossing a season are not counted twice."""
import numpy as np
from hashlib import sha256
from pin import DAY, digest
from sphere import N


def audit(file,p,identity):
    n=identity['steps']
    with np.load(file) as h:
        start,active=h['initial'],h['active']
    assert start.shape==(N//8,) and active.shape==(4*n,N//8)
    assert active.dtype==start.dtype==np.uint8
    dt=90*DAY/n
    previous=np.unpackbits(start).astype(bool)
    summaries=[]
    for i,packed in enumerate(np.split(active,4)):
        mask=np.unpackbits(packed,axis=1).view(bool)
        on=mask[0]&~previous
        later=mask[1:]&~mask[:-1]
        starts=on+later.sum(0)
        seconds=mask.sum(0)*dt
        assert np.array_equal(starts,p['starts'][i])
        assert np.allclose(seconds,p['activeSeconds'][i],rtol=1e-14)
        assert np.array_equal(seconds>0,p['convective'][i]>0)
        previous=mask[-1]
        summaries.append(dict(starts=int(starts.sum()),throughout=int(mask.all(0).sum()),
            intermittent=int((mask.any(0)&~mask.all(0)).sum()),activity=digest(packed)))
    return dict(seconds=dt,hash=sha256(start.tobytes()+active.tobytes()).hexdigest(),seasons=summaries)
