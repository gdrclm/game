"""One fixed atmospheric release. Change graph, profile and delay separately."""
import sys,json
from pathlib import Path
import numpy as np
from pin import setup,KM,DAY,SHAPE,digest
from sphere import Planet,Flow
from vertical import lower_fraction
from cloud_check import pulse,profile
from planet_run import inputs
from cycle import State


def test(d,t):
    p=Planet()
    ref,wall,c,_,z,l,a=setup(d,0)
    b=lower_fraction(np.maximum(0,z)*KM,l,c,a)
    _,sphere,cols,weight,_,_,_,meta,_=inputs(p,d,0)
    w=json.loads((d/'causal-slip/i/2027808484-natural.json').read_bytes())['fields']['prevailingWindField']
    u,v=[np.asarray(w[k+'Values']) for k in ('x','y')]
    speed=c[0].speed
    wind=(p.east*u[:,None]+p.south*v[:,None])*(speed.ravel()/np.hypot(u,v))[:,None]
    assert digest(wind)==meta['wind']
    q,_=p.project(a,wind)
    matched=Flow(p,a,q)
    s=State(**np.load(t/'initial.npz'))
    assert s.signature()==profile['initial']
    n=int(np.ceil(DAY/min(f.limit for f in (wall.flow,matched,sphere.flow))))
    steps=[('L',wall.flow,c,b,'fast'),('faces',matched,c,b,'fast'),
           ('latitude',sphere.flow,cols,weight,'fast'),('delay',sphere.flow,cols,weight,'uniform'),
           ('restored',wall.flow,c,b,'fast')]
    out={}
    for key,flow,cc,bb,mode in steps:
        v,ppt,m,h,err=pulse(flow,cc[0],bb[0],s.vapor,n,DAY/n,mode,b[0])
        if key=='delay':
            assert np.array_equal(oldv,v)
            assert abs(float((ppt+m+h-prev).mean()))<1e-10
        out[key]=dict(hash=digest(v,ppt,m,h),peak=float(ppt.max()),oldPeakCell=float(ppt[79,0]),
            mean=float(ppt.mean()),cloud=float(m.mean()),falling=float(h.mean()),error=err)
        if key not in ('L','restored'):
            out[key]['changeFromPrevious']=float(abs(ppt-prev).sum()/prev.sum())
        oldv,prev=v,ppt
    assert out['L']==out['restored']
    assert all(out[k]['changeFromPrevious']>0 for k in ('faces','latitude','delay'))
    return dict(seed=ref['info']['seed'],initial=s.signature(),n=n,seconds=DAY/n,experiments=out)


if __name__=='__main__':
    print(json.dumps(test(*map(Path,sys.argv[1:])),allow_nan=False,indent=1))
