"""One-sided traces of the preserved regional reconstruction at exactly the same wet/dry interfaces."""
from pathlib import Path
import numpy as np
import sys
import json
from ground import E,read,read_solid,Planet,fingerprint
from pin import KM
from sphere import xyz,arc
from coast_metric import across,coordinates,faces,check_macro,measure,DX,DY,SLOTS,SIDE
from proof4 import unpack
from physical_access import content
from tiles import assemble

SCENARIOS=('centered','extrema','sign','both')


def gradient(p,z,n,source):
    if source not in SCENARIOS or not isinstance(n,int) or n<2:
        raise ValueError('reconstruction')
    nbh=z[p.neighbors]-z[:,None]
    dx=(nbh[:,0]-nbh[:,1])*.5
    dy=(nbh[:,2]-nbh[:,3])*.5
    # Max of the four corner-centre deviations on an n by n stencil.
    span=(abs(dx)+abs(dy))*((n-1)/(2*n))
    bound=np.maximum(span,1e-300)
    extrem=np.minimum(-nbh.min(1),nbh.max(1))
    sign=abs(z)*(1-4*np.finfo(float).eps)
    scale=np.ones_like(z)
    if source in ('extrema','both'):
        scale=np.minimum(scale,np.maximum(0.,extrem/bound))
    if source in ('sign','both'):
        scale=np.minimum(scale,sign/bound)
    return dx*scale,dy*scale,scale


def trace(z,g,key,d):
    x,y=coordinates(key)
    cell=key//SLOTS
    a=x+DX[d]/(2*SIDE)
    b=y+DY[d]/(2*SIDE)
    gx,gy=(v[cell] for v in g[:2])
    h=z[cell]+gx*(a-cell%256)+gy*(b-cell//256)
    slope=gx*DX[d]+gy*DY[d]
    return a,b,h,slope


def approach(t,n):
    x,y,h,r,d=t
    u=.5/n
    return xyz(x-DX[d]*u,y-DY[d]*u),h-u*r


def metric(x,weight):
    order=np.argsort(x,kind='stable')
    acc=np.cumsum(weight[order])
    med=order[np.searchsorted(acc,.5*acc[-1])]
    high=order[np.searchsorted(acc,.95*acc[-1])]
    return dict(mean=float(np.average(x,weights=weight)),median=float(x[med]),
                p95=float(x[high]),max=float(x.max()))


def sample(a,b,n,km):
    A,x=approach(a,n)
    B,y=approach(b,n)
    distance=arc(A,B)/1000.
    assert np.isfinite(distance).all() and (distance>0).all()
    return dict(slope=metric(abs(x-y)*KM/distance,km),km=metric(distance,km),
                landToWater=int((x<=0).sum()),waterToLand=int((y>0).sum()))


def observe(z,t1,t2,k):
    a=trace(z,t1,*k[0])
    b=trace(z,t2,*k[1])
    assert np.max(arc(xyz(*a[:2]),xyz(*b[:2])))<1e-7
    return (*a,k[0][1]),(*b,k[1][1])


def interface(p,x):
    token,parent,start,points,height,i,j,km=assemble(p,x)
    mask=(height[i]>0)^(height[j]>0)
    a=np.where(height[i[mask]]>0,i[mask],j[mask])
    b=np.where(height[j[mask]]<=0,j[mask],i[mask])
    pairs=np.column_stack([token[a],token[b]])
    pos,d,length=faces(p,pairs,4)
    check,_=check_macro(p,pairs,4)
    a,b=a[pos],b[pos]
    reverse,e=np.nonzero(across(p,pairs[:,1])==pairs[:,0,None])
    assert np.array_equal(reverse,pos)
    assert np.array_equal(token[a],pairs[pos,0]) and np.array_equal(token[b],pairs[pos,1])
    assert np.all(parent[a]!=parent[b])
    return ((token[a],d),(token[b],e)),length,check,km[mask][pos],height[a],height[b],pos


def subdivision(p,z,k,n):
    # Now change both the number of transverse samples and the limiter. Use the
    # actual tangent to each physical side and reverse it on the partner chart.
    (a,d),(b,e)=k
    _,one,count=np.unique(a//SLOTS*4+d,return_index=True,return_counts=True)
    assert np.all(count==SIDE)
    g=gradient(p,z,n,'both')
    along=np.tile((np.arange(n)+.5)/n-.5,len(one))
    def section(key,side,u):
        i=np.repeat(key[one]//SLOTS,n)
        h=np.repeat(side[one],n)
        x=DX[h]*(.5-.5/n)+DY[h]*u
        y=DY[h]*(.5-.5/n)-DX[h]*u
        centre=xyz(i%256+x,i//256+y)
        top=z[i]+(g[0][i]*x+g[1][i]*y)
        return i,h,centre,top,x,y
    A,D,U,land,x,y=section(a,d,along)
    B,H,V,sea,r,t=section(b,e,-along)
    def face(i,h,xx,yy):
        return xyz(i%256+xx+DX[h]/(2*n),i//256+yy+DY[h]/(2*n))
    assert np.max(arc(face(A,D,x,y),face(B,H,r,t)))<1e-7
    assert (land>0).all() and (sea<=0).all()
    span=arc(U,V)/1000.
    length=measure(A%256+x,A//256+y,D,1./n,64//n)
    return dict(n=len(length),totalKm=float(length.sum()),slope=metric((land-sea)*KM/span,length),
                separation=metric(span,length),drop=metric((land-sea)*KM,length))


def study(out,p,r):
    s=r['seed']
    m,x=read_solid(out,s)
    assert fingerprint(m)==r['origin'] and m['physical']==r['physical']
    k,length,check,dist,land,sea,pos=interface(p,x)
    z=x['z']
    A,B=(v[0]//SLOTS for v in k)
    parentDist=arc(p.xyz[A],p.xyz[B])/1000
    parent=(z[A]-z[B])*KM/parentDist
    actual=(land-sea)*KM/dist
    shared=(A%256//128)!=(B%256//128)
    def box(a,b):
        jump=a[2]-b[2]
        return dict(traces=metric(abs(jump)*KM,length),positive=int((jump>1e-13).sum()),
            negative=int((jump< -1e-13).sum()),ratio=float(length@abs(jump)/(length@(land-sea))),
            fixed={str(n):sample(a,b,n,length) for n in (4,8,16,32,64)})
    cases={}
    for mode in SCENARIOS:
        g=gradient(p,z,8,mode)
        a,b=observe(z,g,g,k)
        cases[mode]=box(a,b)
    # At the actual spacing the reconstructed heights agree with archive values,
    # including zero crossings, cell ownership and both sides of the chart seam.
    P,x1=approach(a,8)
    Q,y1=approach(b,8)
    assert np.allclose(x1,land,rtol=0.,atol=2e-15)
    assert np.allclose(y1,sea,rtol=0.,atol=2e-15)
    assert np.allclose(arc(P,Q)/1000,dist,rtol=0.,atol=1.e-10)
    jump=(a[2]-b[2])*KM
    resolved=(b[3]-a[3])*KM/16.
    assert np.allclose(jump+resolved,(land-sea)*KM,rtol=0.,atol=2e-13)
    resampled={str(n):subdivision(p,z,k,n) for n in (4,8,16,32,64)}
    assert max(abs(v['totalKm']-resampled['4']['totalKm']) for v in resampled.values())<1.e-7
    assert abs(resampled['8']['slope']['mean']-cases['both']['fixed']['8']['slope']['mean'])<1.e-6
    i=int(actual.argmax())
    test=dict(tokens=[int(q[0][i]) for q in k],parents=[int(A[i]),int(B[i])],
           landKm=float(land[i]*KM),depthKm=float(-sea[i]*KM),distance=float(dist[i]),
           profile=float(actual[i]),parent=float(parent[i]),jumpKm=float(jump[i]),localKm=float(resolved[i]))
    def compare(mask):
        w=length[mask]
        if not len(w):
            return None
        return dict(km=float(w.sum()),n=len(w),observed=metric(actual[mask],w),parent=metric(parent[mask],w),
            residualRatio=float(w@jump[mask]/(w@((land[mask]-sea[mask])*KM))),
            discrepancy=int((abs(jump[mask])>abs(resolved[mask])).sum()),
            meanAbsoluteJumpKm=float(np.average(abs(jump[mask]),weights=w)))
    raw=dict(tokens=np.column_stack([q[0] for q in k]),km=length,distance=dist,
           parentDistance=parentDist,parentSlope=parent,observedSlope=actual,stepKm=jump,localKm=resolved,
           first=pos,direction=k[0][1])
    outdir=out/'bearing'
    outdir.mkdir(exist_ok=True)
    file=outdir/f'{s}.npz'
    np.savez_compressed(file,**raw)
    assert content(unpack(file))==content(raw)
    print(s,len(pos),check['seams'],compare(length>0)['residualRatio'],
          [round(t['slope']['mean'],4) for t in resampled.values()],file=sys.stderr,flush=True)
    return dict(seed=s,surface=r['origin'],signature=content(raw),coverage=check,extreme=test,
         all=compare(length>0),interior=compare(~shared),seam=compare(shared),controls=cases,resampled=resampled)


def planar(p):
    z=(np.arange(32768)%256-64.5).astype(float)
    y=28
    i,j=256*y+65,256*y+64
    r=np.arange(8)*8
    u,v=i*64+r,j*64+r+7
    assert np.array_equal(across(p,u)[:,1],v)
    key=((u,np.ones(8,int)),(v,np.zeros(8,int)))
    reports=[]
    for n in (4,8,16,32,64):
        w=gradient(p,z,n,'both')
        a,b=observe(z,w,w,key)
        assert np.all(a[2]==b[2]) and np.all(a[2]==0)
        data=sample(a,b,n,np.ones(8))
        reports.append(data['slope']['mean'])
    assert abs(max(reports)/min(reports)-1)<1e-3
    x=np.where(z>0,.5,-.5)
    w=gradient(p,x,8,'both')
    a,b=observe(x,w,w,key)
    assert np.all(a[2]-b[2]==1) and np.all(a[3]==0) and np.all(b[3]==0)
    return dict(affine=reports,sharp=[sample(a,b,n,np.ones(8))['slope']['mean'] for n in (4,8,16,32,64)])


if __name__=='__main__':
    out=Path(sys.argv[1])
    p=Planet()
    cases=read(E/'ground.json')+read(E/'ground-hold.json')
    ids=list(map(int,sys.argv[2:])) or range(len(cases))
    if len(set(ids))!=len(ids) or any(t<0 or t>=len(cases) for t in ids):
        raise ValueError('unknown surface')
    print(json.dumps(dict(planar=planar(p),worlds=[study(out,p,cases[k]) for k in ids]),indent=1,allow_nan=False))
