"""Measured spread of 10-day wind maxima at fixed addresses. No reconstruction between peaks."""
from hashlib import sha256
from pathlib import Path
from io import BytesIO
import json
import sys
import numpy as np


def known(path,expected):
    data=Path(path).read_bytes()
    if sha256(data).hexdigest()!=expected:
        raise ValueError('wind or address source changed since import')
    return np.load(BytesIO(data),allow_pickle=False)


def components(climate,peaks,outside):
    n=len(climate)
    if (peaks.shape!=(n,36) or peaks.dtype!=np.uint16 or outside.shape!=peaks.shape
        or outside.dtype!=bool or climate.shape!=(n,) or climate.dtype.kind!='i'
        or n==0 or climate.min()<0 or climate.max()>=n):
        raise ValueError('wrong addresses or time base')
    # Only consecutive changes observed within the same year and cell.
    # Bins have width 0.1 m/s. The common midpoint offset cancels in differences.
    u=peaks.astype(np.int64)
    change=np.diff(u,axis=1)
    scoped=~(outside[:,1:]|outside[:,:-1])
    per_cell=np.column_stack((outside.sum(1),scoped.sum(1),np.abs(change).sum(1),
        (change**2).sum(1),np.where(scoped,change**2,0).sum(1)))
    order=np.argsort(climate,kind='stable')
    ids,first,size=np.unique(climate[order],return_index=True,return_counts=True)
    by_address=np.add.reduceat(per_cell[order],first,axis=0)
    return np.column_stack((ids,size,by_address)).tolist()


def read(series,digest,grid,mask):
    with known(grid,mask) as a,known(series,digest) as b:
        off=b['outside']
        rows=components(a['climate'],b['blockPeaks'],off)
        # One bit per ten-day block. Keep all 36 bits (JS bitwise operators truncate).
        flags=off.astype(np.int64)@(1<<np.arange(36,dtype=np.int64))
        return dict(rows=rows,flags=flags.tolist())


if __name__=='__main__':
    print(json.dumps(read(*sys.argv[1:]),separators=(',',':'),allow_nan=False))
