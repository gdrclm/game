"""Reproduce the L controls, then isolate storage and numerical transport."""
from pathlib import Path
import hashlib,json,sys
import numpy as np
here=Path(__file__).resolve().parent
v=here.parent/'vertical-exchange'
sys.path.insert(0,str(v))
from cloud import Cloud,Transfer,integrate
from vertical import Exchange,Layers,lower_fraction,columns,DAY,KM,DX,State,integrate as old
from carrier import project
from cycle import Terrain
from pin import setup
from local import tests


def read(key,sha):
    b=(v/'evidence'/(key+'.json')).read_bytes()
    assert hashlib.sha256(b).hexdigest()==sha
    return json.loads(b)


profile=read('profile','e745fca9414e3ccbf7f39b578aba67b6409fb99ddf5775a4b26bc11722ef1130')
baseline=read('local','587f9091bf030a40ad28db18380938ca5c72c47864287763d9fe997b7a9f3592')
cases=dict(fast=None,uniform={},early=dict(order='early'),late=dict(order='late'),
           snowTest=dict(fall=3000.),noFall=dict(fall=np.inf))


def pulse(flow,col,b,q,n,dt,case,initial_b=None):
    op=Exchange(col.capacity,b,dt,1000.)
    kernel=Transfer(dt,**cases[case]) if cases[case] is not None else None
    start=b if initial_b is None else initial_b
    lo,hi=q*start,q*(1-start)
    cloud,fall,p,zero=[np.zeros_like(q) for _ in range(4)]
    initial=q.sum()
    error=0.
    assert dt<=flow.limit
    for _ in range(n):
        lo,hi,taken,j=op.advance(flow,lo,hi,zero)
        assert not taken.any()
        if kernel:
            cloud,fall,r,_=kernel.advance(flow,cloud,fall,j)
        else:
            r=j
        p+=r
        total=(cloud+fall+lo+hi+p).sum()
        assert np.isfinite(total) and min(lo.min(),hi.min(),cloud.min(),fall.min(),r.min())>=0
        assert np.all(lo<=op.lo) and np.all(hi<=op.hi)
        error=max(error,abs(total-initial)/max(1,initial))
    assert error<1e-9
    return lo+hi,p,cloud,fall,float(error)


def ridge(r,sub,case,mirror=False,flat=False,empty=False):
    # Same perturbation, pressure profile and time as L/local.py::band.
    z=np.zeros((1,64*r))
    z[:,24*r:28*r]=3
    a,cols=columns(z,z*0+1,z*0)
    u=4*a.min()/a
    if flat:
        ref,cols=columns(z*0,z*0+1,z*0)
        weights=lower_fraction(z*0,z*0+1,cols,ref)[0]
        cols[0].capacity*=a/ref
    else:
        weights=lower_fraction(z,z*0+1,cols,a)[0]
    c=cols[0]
    q=z*0
    if not empty:
        q[:,10*r:18*r]=c.capacity[0,0]*.9
    if mirror:
        q=q[:,::-1]
        a=a[:,::-1]
        u=-u[:,::-1]
        weights=weights[:,::-1]
        c.capacity=c.capacity[:,::-1]
    f,_=project(a,u,z*0,DX/r,True)
    dt=DX/(8*r*sub)
    h,p,s,j,e=pulse(f,c,weights,q,80*r*sub,dt,case)
    if mirror:
        h,p,s,j=[x[:,::-1] for x in (h,p,s,j)]
    mass=lambda x:float(x.sum()/r)
    return dict(initial=mass(q),P=mass(p),remaining=mass(h),lee=mass(h[:,28*r:]),
                peak=float(p.max()),leeP=mass(p[:,28*r:]),cloud=mass(s),falling=mass(j),
                xmax=int(p.argmax())/r,dt=dt,cfl=dt/f.limit,worst=e)


def synthetic():
    assert tests()==baseline['synthetic']
    result={}
    for key in cases:
        base=ridge(1,1,key)
        rev=ridge(1,1,key,mirror=True)
        for k in ('P','remaining','lee','peak','leeP','cloud','falling'):
            assert np.isclose(base[k],rev[k],atol=1e-9,rtol=1e-10)
        flat=ridge(1,1,key,flat=True)
        cold=ridge(1,1,key,empty=True)
        assert flat['P']<1e-9 and flat['lee']>base['lee']
        assert cold['P']==cold['cloud']==cold['falling']==0
        if key=='noFall':
            assert not base['P'] and base['falling']>0
        else:
            assert base['P']>0
        if key=='fast':
            assert all(np.isclose(base[k],x,atol=1e-10,rtol=1e-10)
                       for k,x in baseline['synthetic']['1000']['base'].items())
        result[key]=dict(base=base,reverse=rev,flat=flat,zero=cold,
                         time=[ridge(1,i,key) for i in (2,4)],
                         space=[ridge(i,1,key) for i in (2,4)])
    return result


def diffusion(r,sub):
    # Unit mass, translated 8 original cells without wrapping or condensation.
    a=np.ones((1,64*r))
    f,_=project(a,4*a,0*a,DX/r,True)
    zero=a*0
    q=zero.copy()
    q[0,8*r]=1
    n=16*r*sub
    dt=DX/(r*8*sub)
    op=Transfer(dt,convert=np.inf,fall=np.inf)
    for _ in range(n):
        q,fall,p,_=op.advance(f,q,zero,zero)
        assert not p.any() and not fall.any()
    pos=(np.arange(a.size)/r-8)
    mean=(q*pos).sum()
    variance=(q*(pos-mean)**2).sum()
    cfl=4*dt/(DX/r)
    exact=n*cfl*(1-cfl)/r**2
    assert np.isclose(q.sum(),1) and np.isclose(mean,8)
    assert np.isclose(exact,variance)
    return dict(dx=DX/r,dt=dt,cfl=cfl,shift=mean,varianceInOriginalCells=variance,
                analyticVariance=exact,effectiveM2perS=variance*DX**2/(2*n*dt))


def analytic():
    # Equal lifetime chain, exact impulse response; all time scales in seconds.
    one=np.ones((1,2))
    z=one*0
    f,_=project(one,z,z,1)
    c,h,p,_=Transfer(1000,1000,1000).advance(f,one,z,z)
    assert np.allclose(c,np.exp(-1)) and np.allclose(h,np.exp(-1))
    assert np.allclose(p,1-2*np.exp(-1))
    # A pulse travels at positive speed until it lands. Receiver centroid
    # follows mean residence, not the full timestep of advection.
    a=np.ones((1,8))
    flow,_=project(a,4*a,0*a,DX,True)
    q=a*0
    q[0,2]=1
    dt=DX/8
    cloud,fall,r,_=Transfer(dt).advance(flow,q,0*q,0*q)
    shift=(np.arange(8)-2)@(cloud+fall+r).ravel()*DX
    age=(1000**2*(-np.expm1(-dt/1000))-300**2*(-np.expm1(-dt/300)))/700
    assert np.isclose(shift,4*age)
    for bad in (dict(convert=-1),dict(fall=0),dict(fall=np.nan),dict(order='invent')):
        try:
            Transfer(1,**bad)
        except ValueError:
            continue
        raise AssertionError('unsafe timescale')
    return dict(equalLifetime=[x[0,0] for x in (c,h,p)],advectedM=shift,expectedM=4*age)


def seasons():
    z=np.zeros((1,2))
    wet=z+1
    a,c=columns(z,z,wet)
    b=lower_fraction(z,z,c,a)
    f,_=project(a,z,z,1)
    g=Terrain(f,wet,z,(z-1).astype(int))
    bare=State.initial(z)
    bare.vapor=c[0].capacity+1
    legacy=Layers.split(bare,b[0])
    fast=Cloud.split(bare,b[0])
    prior,_=old(legacy,g,c[0],b[0],90,1000)
    now,_=integrate(fast,g,c[0],b[0],90,1000,fast=True)
    assert all(np.array_equal(v,now[k]) for k,v in prior.items())
    assert all(np.array_equal(v,getattr(fast,k)) for k,v in vars(legacy).items())
    assert not fast.cloud.any() and not fast.falling.any()
    s=Cloud.split(bare,b[0])
    # Force cloud residence over a season as a storage stress control only.
    slow=90*DAY
    first,_=integrate(s,g,c[0],b[0],90,1000,convert=slow,fall=slow)
    assert s.cloud.min()>0 and s.falling.min()>0 and s.snow.min()>0
    before=s.stocks()
    saved=s.clone()
    assert s.signature()==saved.signature()
    next_,_=integrate(s,g,c[1],b[1],90,1000,convert=slow,fall=slow)
    integrate(saved,g,c[1],b[1],90,1000,convert=slow,fall=slow)
    assert s.signature()==saved.signature()
    assert np.allclose(next_['condensation'],0) and next_['precip'].min()>0
    assert s.snow.sum()>before['snow']
    with_clear=Cloud.split(bare,b[0])
    with_clear.vapor[:]=c[0].capacity*b[0]
    with_clear.upper[:]=c[0].capacity*(1-b[0])
    ctrl,_=integrate(with_clear,g,c[1],b[1],90,1000,convert=slow,fall=slow)
    assert np.allclose(ctrl['precip'],0)
    s.check(bare.vapor.sum())
    return dict(first=before,second=s.stocks(),firstCondensation=first['condensation'].sum(),
                inheritedPrecip=next_['precip'].sum(),clearControl=ctrl['precip'].sum())


def measured(d,t):
    ref,g,cols,_,z,l,a=setup(d,0)
    with np.load(t/'initial.npz') as data:
        s=State(**data)
    assert s.signature()==profile['initial']
    pts=[tuple(x['yx']) for x in profile['section']]
    b=lower_fraction(np.maximum(0,z)*KM,l,cols,a)[0]
    flatA,flat=columns(z*0,l,cols[0].speed)
    fb=lower_fraction(z*0,l,flat,flatA)[0]
    flat[0].capacity*=a/flatA
    rows=[]
    for case in cases:
        for plain in (False,True):
            for sub in (1,2,4):
                if plain and case not in ('fast','uniform'):
                    continue
                n=int(np.ceil(DAY/ref['dt']))*sub
                c,f=(flat[0],fb) if plain else (cols[0],b)
                q,p,sus,j,e=pulse(g.flow,c,f,s.vapor,n,DAY/n,case,initial_b=b)
                if case=='fast':
                    r=next(x for x in baseline['section'] if x['tau']=='1000' and
                           x['flat']==plain and x['steps']==n)
                    assert np.array_equal([p[k] for k in pts],r['P'])
                    assert np.array_equal([q[k] for k in pts],r['vapor'])
                rows.append(dict(mode=case,flat=plain,steps=n,dt=DAY/n,worst=e,
                    peakAtL=p[pts[8]],leeMean=float(np.mean([q[k] for k in pts[9:]])),
                    leeP=sum(p[k] for k in pts[9:]),P=[p[k] for k in pts],
                    vapor=[q[k] for k in pts],cloud=[sus[k] for k in pts],
                    falling=[j[k] for k in pts],depositMean=p.mean(),cloudMean=sus.mean(),
                    fallingMean=j.mean()))
    return rows


if __name__=='__main__':
    data=dict(analytic=analytic(),inheritance=seasons(),ridge=synthetic(),
              diffusion=[diffusion(r,s) for r,s in ((1,1),(1,2),(1,4),(2,1),(4,1))])
    if len(sys.argv)>1:
        data['profile']=measured(*map(Path,sys.argv[1:]))
    print(json.dumps(data,allow_nan=False,indent=1))
