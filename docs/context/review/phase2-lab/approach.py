"""Reach from actual landing pairs, projected only for the binary-state question."""
from pathlib import Path
from functools import lru_cache
import ctypes
import subprocess
from tempfile import TemporaryDirectory
import numpy as np
from scipy.sparse.csgraph import connected_components
from scipy.sparse import csr_matrix

KEYS=('open','otherBody','otherMainland','nearestGroup','localGroup','dryCore','coreToCore','toMainlandCore')


@lru_cache(maxsize=1)
def kernel():
    with TemporaryDirectory() as work:
        so=Path(work)/'approach.so'
        subprocess.run(['c++','-std=c++17','-O3','-Wall','-Wextra','-Werror','-shared','-fPIC',
                        Path(__file__).with_suffix('.cpp'),'-o',so],check=True)
        fn=ctypes.CDLL(str(so)).approach
    ints=np.ctypeslib.ndpointer(np.int32,flags='C_CONTIGUOUS')
    byte=np.ctypeslib.ndpointer(np.uint8,flags='C_CONTIGUOUS')
    fn.argtypes=[ctypes.c_int]*4+[ints,ints,byte,ints,byte,byte]
    fn.restype=ctypes.c_int
    return fn


def measure(i,j,sea,contacts,active):
    n=len(sea)
    if (sea.dtype!=bool or sea.ndim!=1 or active.dtype!=bool or active.ndim!=2 or active.shape[1]!=n
            or contacts.ndim!=2 or contacts.shape[1]!=7 or i.ndim!=1 or i.shape!=j.shape
            or max(n,len(active),len(i),7*len(contacts))>=2**31):
        raise ValueError('incompatible supports')
    def index(arr):
        if arr.dtype.kind not in 'iu' or np.any(arr< -1) or np.any(arr>=2**31):
            raise ValueError('invalid identifier')
        return np.ascontiguousarray(arr,dtype=np.int32)
    a,b=index(i),index(j)
    c=index(contacts)
    if (np.any(a<0) or np.any(b<0) or np.any(a>=n) or np.any(b>=n)
            or np.any(c[:,:3]<0) or np.any(c[:,:3]>=n)):
        raise ValueError('unknown address')
    mask=sea[a]^sea[b]
    x,y=a[mask],b[mask]
    cross=np.unique(np.where(sea[x],y,x).astype(np.int64)*n+np.where(sea[x],x,y))
    actual=np.sort(c[:,0].astype(np.int64)*n+c[:,1])
    if not np.array_equal(cross,actual):
        raise ValueError('incomplete or invented shore')
    out=np.empty((len(active),len(c)),dtype=np.uint8)
    code=kernel()(n,len(i),len(active),len(c),a,b,np.ascontiguousarray(sea,np.uint8),c,
        np.ascontiguousarray(active,np.uint8),out)
    if code:
        raise ValueError('invalid land, root or group '+str(code))
    return out


def reference(i,j,sea,ports,active):
    """Independent graph cut and table of sets. Can run directly on *uncontracted* mixed edges."""
    keep=active[i]&active[j]&(sea[i]==sea[j])
    graph=csr_matrix((np.ones(int(keep.sum()),bool),(i[keep],j[keep])),shape=(len(sea),)*2)
    _,parts=connected_components(graph,directed=False)
    result=np.zeros(len(ports),np.uint8)
    dry,wet,core,body,main,rank,local=ports.T
    valid=active[dry]&active[wet]
    connected=valid&active[core]&(parts[dry]==parts[core])
    water=parts[wet]
    result[valid]=1
    result[connected]|=32
    for bit,origin,targets,group in ((2,valid,valid,None),(4,valid,valid&(main==1),None),
                    (8,valid,valid,rank),(16,valid,valid,local),(64,connected,connected,None),
                    (128,connected,connected&(main==1),None)):
        names=water if group is None else water.astype(np.int64)*2**32+group
        keep=np.ones(len(ports),bool) if group is None else group>=0
        data={}
        for k in np.flatnonzero(targets&keep):
            data.setdefault(names[k],set()).add(body[k])
        for k in np.flatnonzero(origin&keep):
            members=data.get(names[k])
            if members and (body[k] not in members or len(members)>1):
                result[k]|=bit
    return result


def trials():
    # A and B have separate cores. C is across an enclosed sea. D shares A's body.
    i=np.array([0,1,2,3,4,5,7,8,2])
    j=np.array([1,2,3,4,5,6,8,9,10])
    water=np.isin(np.arange(11),[2,3,4,8])
    ports=np.array([[1,2,0,0,0,2,3],[5,4,6,1,1,2,3],[7,8,7,0,0,-1,-1],
                    [9,8,9,2,0,-1,-1],[10,2,10,0,0,2,3]])
    state=np.ones((7,11),bool)
    state[1,3]=False
    state[2,0]=False
    state[3,5]=False
    state[4,4]=False
    state[5,7]=False
    correct=measure(i,j,water,ports,state)
    assert np.array_equal(correct,np.stack([reference(i,j,water,ports,k) for k in state]))
    assert list(correct[:,0])==[255,33,31,33,33,255,255]
    assert correct[1,3]==99 and correct[5,3]==33 and correct[2,4]==255
    assert np.array_equal(correct,measure(j[::-1],i[::-1],water,ports[::-1],state[::-1])[::-1,::-1])
    noGroup=ports.copy()
    noGroup[:,5:]=-1
    assert np.array_equal(correct&231,measure(i,j,water,noGroup,state))
    failures=0
    for malformed in (ports[1:],np.vstack((ports,ports[0])),ports[:,1:],ports*2,ports.astype(float),
                      np.where(ports==6,3,ports),np.where(ports==8,4,ports)):
        try:
            measure(i,j,water,malformed,state)
        except ValueError:
            failures+=1
    assert failures==7 and (correct[0]==correct[-1]).all()
    return dict(bits=KEYS,detached=correct.tolist(),invalid=failures)


if __name__=='__main__':
    import json
    print(json.dumps(trials(),indent=1))
