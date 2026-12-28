"""Spherical wet/dry interfaces. Two borders may connect the same pair of addresses."""
import numpy as np
from sphere import xyz,arc,N

SIDE=8
SLOTS=SIDE**2
DX=np.array([1,-1,0,0])
DY=np.array([0,0,1,-1])


def across(p,keys):
    keys=np.asarray(keys)
    if keys.ndim!=1 or keys.dtype.kind not in 'iu' or (keys<0).any() or (keys>=N*SLOTS).any():
        raise ValueError('shore requires a fine address')
    cell,sub=np.divmod(keys.astype(np.int64),SLOTS)
    q,r=np.divmod(sub,SIDE)
    x=r[:,None]+DX
    y=q[:,None]+DY
    inside=(x>=0)&(x<SIDE)&(y>=0)&(y<SIDE)
    parent=np.where(inside,cell[:,None],p.neighbors[cell])
    pole=(cell[:,None]//256*SIDE+y)
    reflect=(pole<0)|(pole>=128*SIDE)
    xx=np.where(reflect,SIDE-1-r[:,None],x%SIDE)
    yy=np.where(reflect,q[:,None],y%SIDE)
    return parent*SLOTS+yy*SIDE+xx


def measure(x,y,d,width,segments):
    if not isinstance(segments,int) or segments<1:
        raise ValueError('quadrature')
    a=DX[d]*width
    b=DY[d]*width
    def point(u):
        return xyz(x+a/2+b*u,y+b/2-a*u)
    prev=point(-.5)
    result=np.zeros_like(prev[...,0])
    for step in range(segments):
        end=point((step+1)/segments-.5)
        result+=arc(prev,end)
        prev=end
    if not np.all(np.isfinite(result)&(result>0.)):
        raise ValueError('face length')
    return result/1000


def coordinates(key):
    cell,sub=np.divmod(key,SLOTS)
    return cell%256+(sub%SIDE-3.5)/SIDE,cell//256+(sub//SIDE-3.5)/SIDE


def faces(p,pairs,segments):
    if pairs.ndim!=2 or pairs.shape[1]!=2 or not len(pairs) or len(np.unique(pairs,axis=0))!=len(pairs):
        raise ValueError('duplicate or empty contacts')
    a,b=pairs.T
    i,d=np.nonzero(across(p,a)==b[:,None])
    if not np.array_equal(np.unique(i),np.arange(len(a))) or np.any(a//SLOTS==b//SLOTS):
        raise ValueError('invalid bank')
    other=np.nonzero(across(p,b)==a[:,None])
    if not np.array_equal(i,other[0]):
        raise ValueError('nonreciprocal contacts')
    x,y=coordinates(a[i])
    length=measure(x,y,d,1./SIDE,segments)
    u,v=coordinates(b[i])
    reverse=measure(u,v,other[1],1./SIDE,segments)
    if not np.allclose(length,reverse,atol=2.e-10,rtol=0.):
        raise ValueError('different lengths on reverse')
    return i,d,length


def check_macro(p,pairs,segments):
    pos,dir_,length=faces(p,pairs,segments)
    a,b=pairs[pos].T//SLOTS
    group=a*4+dir_
    targets,first,inv,mult=np.unique(group,return_index=True,return_inverse=True,return_counts=True)
    total=np.bincount(inv.ravel(),weights=length)
    assert np.all(mult==SIDE) and np.array_equal(p.neighbors[a,dir_],b)
    z=a[first]
    direct=measure(z%256,z//256,dir_[first],1.,segments*SIDE)
    require=np.abs(total-direct)
    if require.max()>2.e-9:
        raise ValueError('incomplete interface lengths')
    return dict(fronts=len(total),sides=len(pos),unique=len(pairs),km=float(length.sum()),
                errorKm=float(require.max()),seams=int(((a%256//128)!=(b%256//128)).sum())),np.bincount(pos,weights=length)


def geometry(p,t):
    pairs=t.portToken
    wet=t.liquid
    k,j=pairs.T//SLOTS
    require=wet[p.i]^wet[p.j]
    a,b=p.i[require],p.j[require]
    dry=np.where(wet[a],b,a)
    sea=np.where(wet[a],a,b)
    if not np.array_equal(np.unique(k*N+j),np.unique(dry*N+sea)):
        raise ValueError('missing or extraneous macro landing')
    small,coarse=check_macro(p,pairs,2)
    result,km=check_macro(p,pairs,4)
    if result['fronts']!=len(dry):
        raise ValueError('lost macro face')
    result.update(parentKm=float(p.length[require].sum()/1000),centreSumKm=float(t.coastDistance.sum()),
        halfSegmentsKm=small['km'],maxChangeKm=float(abs(km-coarse).max()))
    return result,km


def quarter(test,left,right,n,m):
    # Compare piecewise-constant binary series on their common physical timeline.
    if left.shape[1]!=4*n or right.shape[1]!=4*m or left.shape[0]!=right.shape[0]:
        raise ValueError('unequal span')
    cuts=np.union1d(np.arange(4*n+1,dtype=np.int64)*m,np.arange(4*m+1,dtype=np.int64)*n)
    a=left[:,cuts[:-1]//m]
    b=right[:,cuts[:-1]//n]
    loss=((a^b)&test)>0
    return (loss@np.diff(cuts))/(n*m*4)


def tests(p):
    # Every corner cell on both charts has a double contact.
    cells=np.array([0,127,128,255,32512,32639,32640,32767])
    a=cells*SLOTS+np.where(cells%128==0,0,7)+np.where(cells<256,0,56)
    b=across(p,a)
    other=np.array([r[np.flatnonzero([list(r).count(y)>1 for y in r])[0]] for r in b])
    d=np.column_stack([a,other])
    i,_,length=faces(p,d,4)
    assert np.array_equal(i,np.repeat(np.arange(len(a)),2)) and np.all(length>0)
    reverse=faces(p,d[:,::-1],4)
    assert np.allclose(reverse[2],length,atol=2.e-10,rtol=0)
    for k in (np.vstack([d,d[0]]),d*0,d*0-1,d*0+SLOTS*N):
        try:
            faces(p,k,4)
        except ValueError:
            pass
        else:
            raise RuntimeError('invalid landing')
    x=np.arange(4*17,dtype=np.uint8)[None]
    y=np.repeat(x,2,axis=1)
    assert not quarter(2,x,y,17,34).any()
    y[0,7]^=2
    assert quarter(2,x,y,17,34).item()==1/136
    return dict(corners=len(a),sides=len(i),negative=4)
