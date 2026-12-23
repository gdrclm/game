"""Freshwater evidence at its physical support. Neither a settlement nor a water-quality model."""
import numpy as np
from scipy.sparse import csr_matrix
from scipy.sparse.csgraph import dijkstra
from settings import HERE
from sphere import Planet,N
from tiles import components,digest
from proof4 import reject


def ratio(part,total):
    if (part.shape!=total.shape or not np.isfinite(part+total).all() or
          np.any((part<0)|(total<0)) or np.any(part>total+1.e-9*(1+total))):
        raise ValueError('invalid support or balance')
    valid=total>0
    return np.divide(part,total,out=np.full_like(part,np.nan,dtype=float),where=valid)


def participation(q,square,steps):
    # Avoid a spurious 0/0 for subnormal flow. When squared values underflow
    # their relative precision is unknown, even with a strictly positive flow.
    if (not np.isfinite(q+square).all() or np.any((q<0)|(square<0)) or
        np.any((q==0)&(square!=0)) or type(steps)!=int or steps<=0):
        raise ValueError('incomplete discharge')
    known=(square>np.finfo(float).tiny*steps)&(q>0)
    out=np.full_like(q,np.nan,dtype=float)
    out[known]=ratio((q[known]/np.sqrt(square[known]))**2,np.full(known.sum(),steps))
    if np.any((out[known]<1/steps-1e-10)|(out[known]>1+1e-10)):
        raise ValueError('a source exceeds the observed window')
    return out


def network(p,source,bank,clear):
    # Only non-flooded dry ground. The last half step to a lake is a
    # centre-to-face estimate. Use minimum rather than summing parallel faces.
    if not (source.dtype==bank.dtype==clear.dtype==bool and
            source.shape==bank.shape==clear.shape==(len(p.xyz),)):
        raise ValueError('supply support mismatch')
    if (source&~clear).any() or (bank&clear).any():
        raise ValueError('flooded stream or false shore')
    size=len(clear)
    i,j=p.i,p.j
    km=p.distance/1000
    origin=np.full(size,np.inf)
    for a,b in [(i,j),(j,i)]:
        valid=clear[a]&bank[b]
        np.minimum.at(origin,a[valid],km[valid]/2)
    origin[source]=0
    contacts=np.flatnonzero(np.isfinite(origin))
    # Equal endpoints can correspond to two distinct faces; movement is one edge.
    mask=clear[i]&clear[j]
    keys=np.unique(i[mask]*size+j[mask],return_index=True)
    a,b=np.divmod(keys[0],size)
    w=km[mask][keys[1]]
    g=csr_matrix((np.r_[w,w,origin[contacts]],(np.r_[a,b,np.full(len(contacts),size)],
                 np.r_[b,a,contacts])),shape=(size+1,size+1))
    dist,pred=dijkstra(g,indices=size,return_predecessors=True)
    reach=np.flatnonzero(np.isfinite(dist[:size]))
    assert np.all(clear[reach])
    prev=pred[reach]
    if not len(reach):
        assert len(contacts)==0
    else:
        assert np.all(prev>=0) and np.allclose(dist[prev]+g[prev,reach].A1,dist[reach])
    groups=components(clear,i,j)
    assert np.array_equal(np.isfinite(dist[:size]),clear&np.isin(groups,groups[contacts]))
    return dist[:size],origin


def sample(a):
    keep=np.isfinite(a)
    out=dict(known=int(keep.sum()),missing=int((~keep).sum()))
    if keep.any():
        b=a[keep]
        out.update(min=float(b.min()),mean=float(b.mean()),max=float(b.max()))
    return out


def measure(p,x,o,m):
    dry=x['z']>0
    clear=(o['lake'][8:]==0)&dry[None,:]
    supplied=(o['streamDays'][8:]>0)&clear
    lakes=(o['lakeDays'][8:]>0)&(o['lake'][8:]>0)&dry
    q=o['runoff'][8:].sum(0)
    sq=o['runoffSquared'][8:].sum(0)
    duty=participation(q,sq,4*m['steps'])
    paths,face=[],[]
    for k in range(4):
        dist,reach=network(p,supplied[k],lakes[k],clear[k])
        paths.append(dist)
        face.append(reach)
    paths=np.array(paths)
    perennial=clear.all(0)&~o['inundated'][8:].any(0)
    openAll=(o['streamDays'][8:].sum(0)>=360-1e-8)&perennial
    lakeAll=(o['lakeDays'][8:].sum(0)>=360-1e-8)&lakes.all(0)
    allDays,_=network(p,openAll,lakeAll,perennial)
    each=np.isfinite(paths)
    opportunity=each.all(0)
    assert not np.any(np.isfinite(allDays)&~opportunity)
    # Terminal discharge counts only face exits. Never re-add flow upstream of the exit.
    outlet=(x['down']>=0)&~dry[x['down']]
    expected=np.where(outlet,q,0.)
    assert np.array_equal(expected,o['terminal'][8:].sum(0))
    total=expected.sum()+o['spill'][8:].sum()
    assert abs(total-o['returned'][8:].sum())<=1e-10*total
    # Descriptive discharge distribution. A very small positive exponential
    # remainder is not evidence that a specific consumer could draw water.
    rates=o['runoff'][8:]*p.area/(90*86400)
    extent=rates.min(axis=0)
    summary=dict(rateQuantilesKgS=np.quantile(extent[openAll],[0,.1,.25,.5,.75,.9,1]).tolist() if openAll.any() else [],
        alwaysDry=int(perennial.sum()),land=int(dry.sum()),seasonalDry=clear.sum(1).tolist(),
        streamCells=supplied.sum(1).tolist(),warmLakeCells=lakes.sum(1).tolist(),
        perennialStream=int(openAll.sum()),perennialLake=int(lakeAll.sum()),
        seasonalAccess=each.sum(1).tolist(),reachableEveryPeriod=int(opportunity.sum()),
        allDaysReachable=int(np.isfinite(allDays).sum()),
        distancesKm=[sample(d[main]) for d,main in zip(paths,clear,strict=True)],
        accessToPermanentKm=sample(allDays[perennial]),dutyWeightedByFlow=float(
              np.average(duty[np.isfinite(duty)],weights=q[np.isfinite(duty)])) if np.isfinite(duty).any() else None,
        observedKgSecond=sample(q[q>0]*p.area/(360*86400)),
        dischargeDuty=sample(duty[q>0]),vanishingFlow=int(np.sum((q>0)&~np.isfinite(duty))),
        directKg=float(expected.sum()*p.area),spillKg=float(o['spill'][8:].sum()*p.area),
        spatial=digest(paths,allDays,duty),potability=None)
    return dict(seasonal=paths,allDays=allDays,duty=duty,bank=np.stack(face)),summary


def controls(p):
    clear=np.zeros(N,bool)
    clear[7000:7009]=True
    flow=np.zeros(N,bool)
    flow[7000]=True
    empty=np.zeros_like(clear)
    lake=np.zeros_like(clear)
    lake[7009]=True
    both=network(p,flow,lake,clear)[0]
    assert np.isfinite(both).sum()==9 and both[7000]==0<both[7008]
    cut=clear.copy()
    cut[7003]=False
    assert np.isfinite(network(p,flow,empty,cut)[0]).sum()==3
    assert np.isfinite(network(p,empty,lake,cut)[0]).sum()==5
    assert np.isinf(network(p,empty,empty,clear)[0]).all()
    reject(network,p,flow,clear,clear)
    reject(network,p,lake,empty,clear)
    t=participation(np.array([4.,4.,0.]),np.array([4.,16.,0.]),4)
    assert np.allclose(t[:2],[1,.25]) and np.isnan(t[2])
    reject(participation,np.array([4.]),np.array([2.]),4)
    reject(ratio,np.array([np.nan]),np.array([1.]))
    assert np.array_equal(both,network(p,flow,lake,clear)[0])
    return dict(blocked=True,alternatives=True,empty=True,invalid=4,equalWaterDifferentTiming=True)
