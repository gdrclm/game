"""One fixed atmospheric release plus a common-width synthetic transect."""
import sys,json
from pathlib import Path
import numpy as np
from pin import DAY,KM,digest
from sphere import Planet
from weather import transfer,atmosphere,ZERO,Exchange
from cloud_check import pulse,profile,diffusion,cases,ridge
from cycle import State
from planet_run import inputs
from geology import build


def release(flow,c,b,q,lo,n,fast=False,**params):
    dt=DAY/n
    assert dt<=flow.limit
    op=Exchange(c.capacity,b,dt,1000.)
    kernel=transfer(dt,c.t,**params)
    x=q*lo
    y=q*(1-lo)
    cloud,fall,r,zero=[q*0 for _ in range(4)]
    worst=0.
    for _ in range(n):
        x,y,taken,j=op.advance(flow,x,y,zero)
        assert not taken.any()
        if fast:
            rain=j
        else:
            cloud,fall,rain,_=kernel.advance(flow,cloud,fall,j)
        r+=rain
        sums=np.array([v.sum() for v in (x,y,cloud,fall,r)])
        assert np.isfinite(sums).all() and min(v.min() for v in (x,y,cloud,fall,rain))>=0
        worst=max(worst,abs(sums.sum()/q.sum()-1))
    assert worst<1e-9
    return x+y,r,cloud,fall,float(worst)


def run(d,t):
    p=Planet()
    s=State(**np.load(t/'initial.npz'))
    assert s.signature()==profile['initial']
    pts=[tuple(k['yx']) for k in profile['section']]
    w=json.loads((d/'causal-slip/i/2027808484-natural.json').read_bytes())['fields']['prevailingWindField']
    _,g,c,b,_,z0,_,old,_=inputs(p,d,0)
    z=build(p,d,0)['z']
    prior=atmosphere(p,z0,w,legacy=True)
    assert prior[3]['flux']==old['flux']
    relief=atmosphere(p,z,w,legacy=True)
    wind=atmosphere(p,z,w)
    flatLat=atmosphere(p,z,w,latitude=False)
    n=int(np.ceil(DAY/min(a[0].limit for a in (prior,relief,wind,flatLat))))
    rows={}
    deposits={}
    def sample(name,a,sub=1,**kw):
        f,cols,bb,info,_=a
        x,r,h,j,e=release(f,cols[0],bb[0],s.vapor,b[0],n*sub,**kw)
        deposits[name]=r
        rows[name]=dict(vapor=digest(x),flux=info['flux'],deposit=digest(r),error=e,steps=n*sub,
            section=[r[k] for k in pts],peak=r.max(),mean=r.mean(),cold=r[cols[0].t<ZERO].sum()/r.sum(),
            oldPeak=r[79,0],suspended=h.mean(),falling=j.mean(),CFL=DAY/(n*sub*f.limit))
        return x,r,h,j
    control=sample('atlas1',prior,snowtime=300.)
    assert all(np.array_equal(a,b) for a,b in zip(control,
        pulse(g.flow,c[0],b[0],s.vapor,n,DAY/n,'uniform',b[0])))
    sample('terrain',relief,snowtime=300.)
    sample('wind',wind,snowtime=300.)
    base=sample('joint',wind)
    sample('noLatitudeGradient',flatLat)
    fast=sample('fast',wind,fast=True)
    assert abs((sum(base[1:])-fast[1]).mean())<1e-10
    for name,args in dict(early=dict(order='early'),late=dict(order='late'),slowCold=dict(snowtime=3000.),
                          slowConversion=dict(convert=3000.),half=dict(sub=2),quarter=dict(sub=4)).items():
        sample(name,wind,**args)
    sample('restore',atmosphere(p,z,w))
    assert rows['joint']==rows['restore']
    for k in ('fast','wind','early','late','slowCold','slowConversion'):
        assert rows[k]['vapor']==rows['joint']['vapor']
    changes={}
    for target,source in [('terrain','atlas1'),('wind','terrain')]+[(k,'joint') for k in list(rows)[2:-1] if k!='joint']:
        changes[source+' to '+target]=abs(deposits[target]-deposits[source]).sum()/deposits[source].sum()
    assert min(changes.values())>0
    cases['frozen']=dict(fall=1000.)
    band={}
    for key in ('fast','uniform','frozen','snowTest'):
        base=ridge(1,1,key)
        assert ridge(1,1,key,empty=True)['P']==0 and ridge(1,1,key,flat=True)['P']<1e-9
        assert np.isclose(base['leeP'],ridge(1,1,key,mirror=True)['leeP'])
        band[key]=[ridge(r,u,key) for r,u in [(1,1),(1,2),(1,4),(2,2),(4,1)]]
    return dict(seed=2027808484,initial=s.signature(),yx=pts,day=rows,relativeL1=changes,
        band=band,diffusion=[diffusion(r,u) for r,u in [(1,1),(1,2),(1,4),(2,2),(4,1)]])


if __name__=='__main__':
    print(json.dumps(run(*map(Path,sys.argv[1:])),allow_nan=False,indent=1))
