"""Energetic sensitivity of advected specific humidity at fixed balanced dry-air flux."""
from pathlib import Path
import numpy as np
import sys
import json
from sill_air import columnAbove,projected,probe
from roots import ALL,snapshot,read
from simulation import inputs,SHAPE,Planet
from calendar5 import Schedule
from thermo import specific,G
from vertical import LOW
from convective import CP,LV
from pin import KM
from exposure5 import prescribed_wind

E=Path(__file__).parent/'evidence'


def invert(n2,depth,speed):
    # Top down, E(h)*2 = integral_0^h 2*x*N²(crest-x) dx.
    if n2.ndim!=2 or len(n2)+1!=len(depth) or speed.shape!=n2.shape[1:] or not (
            (n2>=0).all() and (speed>=0).all() and np.isfinite(n2).all() and
            np.isfinite(speed).all() and np.isfinite(depth).all() and
            (np.diff(depth,axis=0)>=0).all() and (depth[0]==0).all()):
        raise ValueError('bad lift coordinate')
    cost=n2*np.diff(depth**2,axis=0)
    full=np.cumsum(cost,axis=0)
    avail=speed**2
    before=np.vstack([np.zeros_like(avail),full[:-1]])
    work=np.clip(avail-before,0.,cost)
    frac=np.divide(work,cost,out=np.ones_like(cost),where=cost>0)
    frac=np.where(before<=avail,frac,0.)
    h=(frac*np.diff(depth**2,axis=0)).sum(0)**.5
    spent=(n2*np.maximum(0.,np.minimum(depth[1:]**2,h*h)-depth[:-1]**2)).sum(0)
    assert np.allclose(spent,np.minimum(avail,full[-1]),rtol=1.e-10,atol=1.e-10)
    return np.minimum(h,depth[-1]),full[-1]


def profile(thermal,phase,donor,crest,base,resolution):
    # Interpolate within the same AFGL intervals as the owner's isobaric integral.
    if not ((crest>base).all() and np.all(base>=0) and np.all(crest<20)):
        raise ValueError('invalid elevation')
    count=int(np.ceil(crest.max()))
    grid=np.arange(count*resolution,-1,-1)[:,None]/resolution
    pos=np.clip(grid,base,crest)
    depth=(crest-pos)*1000.
    k=np.minimum(pos.astype(int),count-1)
    w=pos-k
    lat=np.where(thermal.north,phase,1.-phase)
    table=np.array([thermal.level(t,lat) for t in range(count+1)]).reshape(count+1,2,-1)
    def variable(j):
        a=table[:,j]
        return a[k,donor]*(1.-w)+a[k+1,donor]*w
    p=variable(0)
    t=variable(1)
    mid=(t[:-1]+t[1:])*.5
    press=(p[:-1]+p[1:])*.5
    dh=np.diff(depth,axis=0)
    dt=t[:-1]-t[1:]
    def stability(work,heat):
        gradient=np.divide(work,dh,out=np.zeros_like(work),where=dh>0)
        return G*np.maximum(gradient,0.)/(heat*mid)
    dry=CP*dt+G*dh
    h=specific(t,p)
    wet=dry+LV*(h[:-1]-h[1:])
    # Forward derivative with a same-phase one-sided difference at the ice boundary.
    eps=np.where(mid<273.15,-1.,1.)*np.cbrt(np.finfo(float).eps)*mid
    cap=CP+LV*(specific(mid+eps,press)-specific(mid,press))/eps
    assert (cap>=CP).all()
    return depth,stability(dry,CP),stability(wet,cap)


def limits(thermal,phase,donor,crest,base,speed,resolution):
    depth,dry,moist=profile(thermal,phase,donor,crest,base,resolution)
    return {k:invert(n2,depth,speed) for k,n2 in [('dry',dry),('moist',moist)]}


def controls():
    depths=np.linspace(0,2000,81)[:,None]
    u=np.array([0.,.1,10.,20.,30.])
    n=.01*np.ones((80,len(u)))
    h,w=invert(n*n,depths,u)
    assert np.allclose(h,np.minimum(2000.,u/.01)) and np.allclose(w,400.)
    assert np.all(invert(n*0,depths,u)[0]==2000.)
    n[40:]=0
    assert np.allclose(invert(n*n,depths,u)[0],[0.,10.,2000.,2000.,2000.])
    for n2,d,s in [(-n,depths,u),(n,depths[::-1],u),(n,depths,-u),(n,depths,u*np.nan)]:
        try:
            invert(n2,d,s)
        except ValueError:
            continue
        raise AssertionError('missing rejection')


def test(p,q,s):
    from roots import CONFIRMED
    m,x,obs,w=snapshot(p,q,s)
    wind=prescribed_wind(p,m,obs)
    sched=Schedule(p,x['z'].reshape(SHAPE),inputs(s)['wind'],'cosine',1)
    assert sched.summary()==m['forcing'] and sched.stats==m['flow']
    air=sched.pivotMass.ravel()/LOW
    terrain=np.maximum(x['z'],0)*KM
    shared=np.maximum(terrain[p.i],terrain[p.j])
    peak=int(obs['precip'][8:].sum(0).argmax())
    last=next(v for v in read(E/'sill-air.json') if v['seed']==s)
    assert last['peak']==peak and last['origin']==CONFIRMED[s]['origin']
    pairs=[]
    for j,k in enumerate((0,2)):
        cap=sched.pivots[k][0].capacity.ravel()
        left,right=[columnAbove(sched.thermal,k/2,idx,shared) for idx in (p.i,p.j)]
        common=.5*(left[0]+right[0])
        flux,div=projected(p,common,wind)
        ii=np.where(flux>0,p.i,p.j)
        rising=np.flatnonzero((terrain[ii]<shared)&(flux!=0))
        up=ii[rising]
        crest=shared[rising]
        base=terrain[up]
        weight=abs(flux[rising])
        speed=weight/common[rising]/p.length[rising]
        assert np.isfinite(speed).all() and np.all(speed>0)
        specs=np.where(flux>0,left[1]/left[0],right[1]/right[0])
        def measure(r):
            return probe(p,air,cap,flux,r,r,sched.dt,peak,terrain)
        assert measure(specs)==last['quarters'][j]['modes']['sharedAir_above']
        part={}
        for resolution in (1,2,4):
            versions=limits(sched.thermal,k/2,up,crest,base,speed,resolution)
            part[resolution]={}
            for kind,(h,w2) in versions.items():
                z=np.maximum(base,crest-h/1000.)
                able=speed**2>=w2
                z[able]=base[able]
                draw=specs.copy()
                mass,quantity=columnAbove(sched.thermal,k/2,up,z)
                draw[rising]=quantity/mass
                assert (draw>0).all() and np.allclose(draw[rising[able]],cap[up[able]]/air[up[able]])
                check=measure(draw)
                assert check['overdraw']==check['negative']==0 and check['vapourCFL']<=1.
                delta=(crest-base)*1000.
                part[resolution][kind]=dict(through=int(able.sum()),portion=float(np.average(able,weights=weight)),
                    medianHeightM=float(np.median(h)),meanFraction=float(np.average(h/delta,weights=weight)),
                    blockedAtKm=int(((delta>1000)&(~able)).sum()),zeroStability=int((w2==0).sum()),
                    maxWork=float(w2.max()/2),maxSpeed=float(speed.max()),values=check)
        pairs.append(dict(quarter=k,up=len(up),gt1km=int(np.sum(crest-base>1.)),error=div,division=part))
    print(s,[(round(a['division'][4]['dry']['portion'],3),round(a['division'][4]['moist']['portion'],3)) for a in pairs],
          file=sys.stderr,flush=True)
    return dict(seed=s,origin=last['origin'],peak=peak,quarters=pairs)


if __name__=='__main__':
    controls()
    p=Planet()
    cases=tuple(map(int,sys.argv[2:])) or ALL
    print(json.dumps([test(p,Path(sys.argv[1]),s) for s in cases],indent=1,allow_nan=False))
