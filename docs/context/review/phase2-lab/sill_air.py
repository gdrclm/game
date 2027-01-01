"""Orographic no-lift limit. Static saturated donor diagnostic, not applied as weather."""
from pathlib import Path
import sys
import json
import numpy as np
from scipy import sparse
from scipy.sparse.linalg import factorized
from roots import ALL,snapshot
from simulation import inputs,SHAPE,Planet
from calendar5 import Schedule
from sphere import transport,dot
from thermo import specific,G
from vertical import LOW
from pin import KM
from exposure5 import prescribed_wind


def columnAbove(thermal,phase,idx,height):
    # Evaluate the column on its own side of the face at prescribed common base.
    lat=np.where(thermal.north,phase,1.-phase)
    ls=[thermal.level(k,lat) for k in range(21)]
    def at(j):
        return tuple(v.ravel()[idx] for v in ls[j])
    cap=np.zeros_like(height)
    mass=np.zeros_like(height)
    for k in range(20):
        d=np.clip(height-k,0,1)
        p,t=at(k)
        q,u=at(k+1)
        y=p+d*(q-p)
        dm=(y-q)/G
        cap+=.5*dm*(specific(t+d*(u-t),y)+specific(u,q))
        mass+=dm
    if not ((cap>0).all() and (mass>0).all() and np.isfinite(cap+mass).all()):
        raise ValueError('invalid common column')
    return mass,cap


def projected(p,opening,wind):
    i,j=p.i,p.j
    velocity=.5*dot(p.normal,transport(p.xyz[i],p.mid,wind[i])+transport(p.xyz[j],p.mid,wind[j]))
    q=opening*velocity
    w=p.w*opening
    solve=factorized((p.B@sparse.diags(w)@p.B.T)[1:,1:].tocsc())
    scale=max(1.,np.max(abs(q)))
    for _ in range(2):
        phi=np.r_[0.,solve((p.B@q)[1:])]
        q-=w*(phi[i]-phi[j])
    error=float(np.max(abs(p.B@q))/scale)
    if error>1.e-11:
        raise ArithmeticError('dry mass imbalance')
    return q,error


def probe(p,air,vap,flux,left,right,dt,peak,terrain):
    i,j=p.i,p.j
    outgoing=np.where(flux>0,i,j)
    entering=np.where(flux>0,j,i)
    slope=terrain[entering]>terrain[outgoing]
    column=abs(flux)*(dt/p.area)
    amount=column*np.where(flux>0,left,right)
    def mix(through):
        return np.bincount(outgoing,through,minlength=len(air))
    dry=mix(column)
    wet=mix(amount)
    moved=np.bincount(entering,amount,minlength=len(vap))-wet
    assert np.isclose(moved.sum(),0.,rtol=0.,atol=2.e-8)
    gain=np.maximum(0.,moved)
    remain=vap+moved-gain
    assert np.isclose(remain.sum()+gain.sum(),vap.sum(),rtol=1.e-14)
    return dict(positiveKgM2=float(gain[peak]),neighborhoodPeakKgM2=float(gain[p.neighbors[peak]].max()),
                averageKgM2=float(gain.mean()),maximumKgM2=float(gain.max()),peakCell=int(gain.argmax()),
                physicalMaxKm=float(terrain[gain.argmax()]),atSea=float(gain[terrain==0].sum()/gain.sum()) if gain.sum()>0 else None,
                upliftKgM2=float(amount[slope].sum()/len(vap)),
                uphillAir=float(column[slope].sum()/len(air)),airCFL=float((dry/air).max()),
                vapourCFL=float((wet/vap).max()),overdraw=int(np.sum(wet>vap+1.e-10)),
                negative=int(np.sum(remain< -1.e-10)),residual=float(moved.sum()))


def run(p,q,s):
    from roots import CONFIRMED
    m,x,obs,w=snapshot(p,q,s)
    wind=prescribed_wind(p,m,obs)
    sched=Schedule(p,x['z'].reshape(SHAPE),inputs(s)['wind'],'cosine',1)
    assert sched.summary()==m['forcing'] and sched.stats==m['flow']
    air=sched.pivotMass.ravel()/LOW
    terrain=np.maximum(x['z'],0)*KM
    shared=np.maximum(terrain[p.i],terrain[p.j])
    peak=int(obs['precip'][8:].sum(0).argmax())
    flux,qa=p.project(air,wind)
    assert qa['flux']==m['flow']['flux']
    cases=[]
    for quarter in (0,2):
        cap=sched.pivots[quarter][0].capacity.ravel()
        left,right=[columnAbove(sched.thermal,quarter/2,idx,shared) for idx in (p.i,p.j)]
        for idx,(mass,v) in zip((p.i,p.j),(left,right),strict=True):
            equal=terrain[idx]==shared
            assert np.allclose(mass[equal],air[idx[equal]],atol=1.e-8,rtol=0.)
            assert np.allclose(v[equal],cap[idx[equal]],atol=1.e-10,rtol=0.)
            assert (mass<=air[idx]+1.e-8).all() and (v<=cap[idx]+1.e-10).all()
        common=.5*(left[0]+right[0])
        alt,div=projected(p,common,wind)
        relativeMax=max(abs(alt-flux))/np.max(abs(flux))
        values={}
        for name,f in (('original',flux),('sharedAir',alt)):
            for mode,(a,b) in (('column',(cap[p.i]/air[p.i],cap[p.j]/air[p.j])),
                                ('above',(left[1]/left[0],right[1]/right[0]))):
                values[name+'_'+mode]=probe(p,air,cap,f,a,b,sched.dt,peak,terrain)
        cases.append(dict(quarter=quarter,massResidual=div,flowChange=float(relativeMax),modes=values))
    print(s,[(round(v['modes']['original_column']['positiveKgM2'],3),
              round(v['modes']['sharedAir_above']['positiveKgM2'],3)) for v in cases],file=sys.stderr,flush=True)
    return dict(seed=s,origin=CONFIRMED[s]['origin'],peak=peak,quarters=cases)


def checks(p):
    air=np.full(len(p.lat),1.e4)
    vapor=air*.003
    v=p.east.copy()
    q,m=p.project(air,v)
    alt,div=projected(p,np.full(len(p.i),air[0]),v)
    assert np.allclose(q,alt,rtol=1.e-11,atol=.01)
    r=probe(p,air,vapor,q,vapor[p.i]/air[p.i],vapor[p.j]/air[p.j],1200.,1,np.zeros_like(vapor))
    assert r['maximumKgM2']<1.e-11


if __name__=='__main__':
    p=Planet()
    checks(p)
    cases=tuple(map(int,sys.argv[2:])) or ALL
    print(json.dumps([run(p,Path(sys.argv[1]),s) for s in cases],indent=1,allow_nan=False))
