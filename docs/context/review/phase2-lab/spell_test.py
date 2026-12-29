"""Exhaustive marginal reconstruction for peak and phase, including endpoint ranks."""
from pathlib import Path
import json,sys
import numpy as np
from spell_library import library,group,pick,LEVELS,WIDTH,content
from spell_events import episode,SLOTS


def test(root):
    t,z=library(root)
    g=z['group']
    r=np.arange(len(g)-1)
    l=z['cut'][g]
    q=z['cut']
    row=np.repeat(r,np.diff(l))
    band=np.repeat(np.arange(len(q)-1),np.diff(q))
    def diff(a,i):
        d=np.diff(a,prepend=0.)
        d[i[:-1]]=a[i[:-1]]
        assert (d>0).all() and (a[i[1:]-1]==1.).all()
        return d
    w=diff(z['rankCDF'],l)
    mass=np.add.reduceat(w,q[:-1])
    v=diff(z['phaseCDF'],q)
    p=mass[band]*v
    uniform=z['rankCDF']-.5*w
    phase=z['phaseCDF']-.5*v
    assert np.array_equal(pick(z,row,uniform),z['ranked'])
    assert np.array_equal(pick(z,row,uniform,phase),z['ordered'])
    for j in (0.,1.):
        h=l[:-1] if j==0 else l[1:]-1
        val=np.full(len(r),j)
        assert np.array_equal(pick(z,r,val,val),z['ordered'][h])
        assert np.array_equal(pick(z,r,val),z['ranked'][h])
    def moments(a,wt):
        peaks=a.max(axis=1)
        return np.stack([np.add.reduceat(wt*b,l[:-1])
            for b in (np.ones(len(row)),peaks,*(np.mean(a>=10*c,1) for c in LEVELS))])
    left=moments(z['ordered'],p)
    right=moments(z['ranked'],w)
    assert np.allclose(left,right,atol=2.e-12,rtol=0.)
    assert np.array_equal(np.sort(np.max(z['ordered'],1)),np.sort(np.max(z['ranked'],1)))
    checks=[]
    def refuse(label,fn,*args):
        try:
            fn(*args)
        except ValueError:
            checks.append(label)
        else:
            raise AssertionError(label)
    for j,v0 in enumerate((-1.,1.01,float('nan'),float('inf'))):
        x=np.array([v0])
        refuse('rank'+str(j),pick,z,r[:1],x)
        refuse('phase'+str(j),pick,z,r[:1],uniform[:1],x)
    for name,value in [('negative',-1),('outside',len(r)),('float',1.),('oversize',np.uint64(2**64-1))]:
        refuse(name,pick,z,np.array([value]),uniform[:1])
    source=np.array([[280.,21.,100540.,4.,.25,0.,1.,0.,.1]])
    raw=group(t,z,source)
    for j,v0 in enumerate((0.,-1.,0.,-2.,1.1,.2,0.,1.01,-.1)):
        bad=source.copy()
        bad[0,j]=v0
        refuse('field'+str(j),group,t,z,bad)
    assert np.array_equal(group(t,z,source),raw)
    # A true crossing of a ten-day boundary, one censored event at each end.
    v0=np.zeros((1,SLOTS))
    v0[0,[0,1,WIDTH-1,WIDTH,-1]]=19.
    v0[0,WIDTH]=22.
    s=episode(v0,np.array([100]),np.ones(1),17.2)
    assert (s['episodes'],s['whole'],s['duration'],s['peak'],s['across'],s['starts'])==(3,1,12.,22.,1.,2.)
    assert episode(v0,np.array([100]),np.ones(1),24.5)['peak'] is None
    return dict(library=content(z),donors=len(row),groups=len(r),endpoints=4*len(r),
        peakAndDutyError=float(np.max(abs(left-right))),negative=checks,censored=s)


if __name__=='__main__':
    print(json.dumps(test(Path(sys.argv[1])),indent=1,allow_nan=False))
