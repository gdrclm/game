"""One-day fixed-state release and analytic equal-flux controls."""
import sys,json
import numpy as np
from pathlib import Path
from pin import setup,HERE
from vertical import Exchange,Layers,lower_fraction,columns,DAY,KM,DX,State
from carrier import project
from thermo import air


def release(flow,c,b,lo,hi,n,dt,tau):
    op=Exchange(c.capacity,b,dt,tau)
    total=(lo+hi).sum()
    p=lo*0
    q=lo+hi
    for _ in range(n):
        lo,hi,_,fall=op.advance(flow,lo,hi,lo*0)
        p+=fall
        assert np.isfinite(p).all() and min(lo.min(),hi.min(),p.min())>=0
        assert (lo<=op.lo).all() and (hi<=op.hi).all()
        assert abs(float((lo+hi+p).sum()-total))<1e-9*max(1,total)
        if tau==0:
            q,_,_,_=air(flow,dt,q,c.capacity,p*0,p*0)
            assert np.allclose(lo+hi,q,atol=1e-10,rtol=1e-10)
    return lo+hi,p


def band(r,sub,tau,mirror=False,flat=False,empty=False):
    # Constant mass transport. Same actual depth of air per location in each
    # pair of runs, with/without an orographic saturation contrast.
    z=np.zeros((1,64*r))
    z[:,24*r:28*r]=3
    a,cols=columns(z,z*0+1,z*0)
    flux=a.min()*4
    u=flux/a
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
    flow,_=project(a,u,z*0,DX/r,True)
    result,p=release(flow,c,weights,q*weights,q*(1-weights),80*r*sub,
                     DX/(8*r*sub),tau)
    if mirror:
        result=result[:,::-1]
        p=p[:,::-1]
    return dict(initial=float(q.sum()/r),P=float(p.sum()/r),remaining=float(result.sum()/r),
                lee=float(result[:,28*r:].sum()/r),peak=float(p.max()))


def tests():
    out={}
    for tau in [0,1000,10000,np.inf]:
        base=band(1,1,tau)
        rev=band(1,1,tau,True)
        assert np.allclose(list(base.values()),list(rev.values()),atol=1e-10)
        flat=band(1,1,tau,flat=True)
        assert flat['P']<1e-9 and base['P']>0 and flat['lee']>base['lee']
        assert not band(1,1,tau,empty=True)['P']
        out[str(tau)]=dict(base=base,flat=flat,reverse=rev,
            time=[band(1,k,tau) for k in (2,4)],space=[band(k,1,tau) for k in (2,4)])
    x=np.array([.25])
    op=Exchange(x*4,x,1,1)
    l,h=op.mix(x,x*0)
    assert np.isclose(l+h,.25) and np.isclose(l,.25*(.25+.75*np.exp(-.5)))
    return out


def measured(d,t):
    r,g,c,s,z,l,a=setup(d,0)
    profile=json.loads((HERE/'evidence/profile.json').read_bytes())
    s=State(**np.load(t/'initial.npz'))
    assert s.signature()==profile['initial']
    pts=[tuple(x['yx']) for x in profile['section']]
    b=lower_fraction(np.maximum(0,z)*KM,l,c,a)[0]
    st=Layers.split(s,b)
    ref,flat=columns(z*0,l,c[0].speed)
    fb=lower_fraction(z*0,l,flat,ref)[0]
    flat[0].capacity*=a/ref
    rows=[]
    for tau in (0,1000,10000,np.inf):
        for plain in (False,True):
            for sub in (1,2,4):
                n=int(np.ceil(DAY/r['dt']))*sub
                q,p=release(g.flow,(flat if plain else c)[0],fb if plain else b,
                            st.vapor,st.upper,n,DAY/n,tau)
                rows.append(dict(tau=str(tau),flat=plain,steps=n,dt=DAY/n,P=[p[k] for k in pts],
                    vapor=[q[k] for k in pts],peak=p[pts[8]],leeMean=float(np.mean([q[k] for k in pts[9:]]))))
    return rows


if __name__=='__main__':
    d,t=map(Path,sys.argv[1:])
    a=tests()
    assert a==tests()
    print(json.dumps(dict(synthetic=a,section=measured(d,t)),allow_nan=False,indent=1))
