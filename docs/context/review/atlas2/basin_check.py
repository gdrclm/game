"""Reproduce the fixed terminal case, then audit the hierarchy on both surfaces."""
import json
from pathlib import Path
import sys
from types import SimpleNamespace
import numpy as np
from basin import Basins,KGM
from sphere import Planet
from pin import SHAPE
from weather import State,integrate
from geology import build

HERE=Path(__file__).resolve().parent


def close(x,y):
    np.testing.assert_allclose(x,y,atol=1e-11,rtol=2e-12)


def line(h,wet=None):
    # Height units chosen for 1 kg/m² per unit of water column at full area.
    z=np.array([h],float)/KGM
    i=np.arange(len(h)-1)
    p=SimpleNamespace(area=1020.,i=i,j=i+1)
    down=np.full(z.shape,-1,int)
    for k in range(len(h)):
        dest=min(range(max(k-1,0),min(k+2,len(h))),key=h.__getitem__)
        if h[dest]<h[k]:
            down[0,k]=dest
    b=Basins(p,z,down,None if wet is None else np.array([wet]))
    return b,State.initial(np.zeros_like(z))


def step(b,state,j,amount):
    total=sum(state.stocks().values())+amount
    state.land.flat[j]+=amount
    before=state.liquid.copy()
    out=b.route(state.lake,state.land,state.liquid)
    state.check(total)
    close(state.liquid-before,out)
    return out


def fixtures(p):
    b,s=line([1,3,1,4,0])
    assert not step(b,s,0,0).any() and not s.lake.any()
    step(b,s,0,1)
    close(s.lake,[[1,0,0,0,0]])
    threshold=b.tree[1]['cap']
    assert not step(b,s,0,threshold-1).any()
    assert not s.lake[0,2] and not b.tree[1]['passed']
    step(b,s,0,1)
    close(s.lake,[[2,0,1,0,0]])
    step(b,s,0,2)
    close(s.lake,[[7/3,1/3,7/3,0,0]])
    close(step(b,s,2,5),[[0,0,0,0,3]])
    close(s.lake,[[3,1,3,0,0]])
    merged=b.trace(b.roots[0])
    close(merged['capacityM3'],7.)
    # Evaporate below the shared sill: a dry divide must reappear.
    take=np.minimum(s.lake,1.5)
    s.lake-=take
    s.vapor+=take
    step(b,s,0,0)
    close(s.lake,[[1.5,0,1.5,0,0]])
    s.check(10.)
    # Expansion absorbs pre-existing film without losing water.
    q,mixed=line([0,4,2,1],[1,0,0,.5])
    mixed.land[0,2]=.5
    step(q,mixed,3,1.5)
    close(mixed.lake,[[0,0,1,1]])
    assert not mixed.land.any()
    close(q.report(mixed.lake)['wetM2'],1530)
    evap=evaporation(q,mixed)
    # A second and third terminal may retain spill before it reaches the sea.
    q,s=line([0,3,1,4,1,5,1])
    out=step(q,s,6,11)
    close(s.lake,[[0,0,2,0,3,0,4]])
    close(out,[[2,0,0,0,0,0,0]])
    totals=q.report(s.lake)
    close(totals['oceanReturnKg'],2*q.area)
    close(totals['internalTransfersKg'],(7+4)*q.area)
    # Same threshold on two separate exits; stable first face wins.
    q,s=line([0,3,1,3,0])
    close(step(q,s,2,4),[[2,0,0,0,0]])
    tied=q.trace(1)
    # First chart west to second chart east. Opposite array edge is real here.
    z=np.zeros(SHAPE)
    j=65*256
    z.flat[j]=1/KGM
    z.flat[p.neighbors[j]]=4/KGM
    z.flat[j+255]=2/KGM
    q=Basins(p,z,p.drainage(z)[0])
    s=State.initial(np.zeros_like(z))
    out=step(q,s,j,2)
    trace=q.trace(q.leaf[j])
    assert trace['edge']==[j,j+255] and out.flat[trace['receiver']]>0
    close(out.sum(),1.)
    for invalid in [np.ones_like(z),np.full_like(z,np.nan)]:
        try:
            Basins(p,invalid,p.drainage(z)[0])
        except ValueError:
            continue
        raise AssertionError('Expected invalid terrain')
    bad=p.drainage(z)[0]
    bad.flat[j]=j+4
    try:
        Basins(p,z,bad)
    except ValueError:
        pass
    else:
        raise AssertionError('Expected nonlocal drainage rejection')
    return dict(merged=merged,splitByEvaporation=True,evaporation=evap,cascade=totals,
                equalSaddles=tied,seam=trace,emptySourceKg=0.,invalidTerrainRejected=True,nonlocalRejected=True)


def evaporation(b,s):
    # Exercise the actual nine-stock exchange on a stationary warm mixed cell.
    z=b.z.reshape(b.shape)
    down=b.down.reshape(b.shape)
    src=np.flatnonzero(down>=0)
    s.liquid[0,3]=2.
    total=sum(s.stocks().values())
    flow=SimpleNamespace(advance=lambda a,dt:(a,0.))
    g=SimpleNamespace(flow=flow,wet=1-b.frac.reshape(b.shape),water=z<=0,
                      sink=(down<0)&(z>0),donor=src,receiver=b.down[src],tau=np.ones(len(src)))
    c=SimpleNamespace(t=z*0+290,capacity=z*0+10,exchange=0.,fraction=lambda dt:.1,potential=0.)
    r,worst=integrate(s,g,c,z*0+.5,1,b,fast=True)
    s.check(total)
    close(r['evap'],[[0,0,1,1]])
    close(s.liquid,[[0,0,0,1.5]])
    close(s.lake,[[0,0,0,.5]])
    return dict(takenKg=float(r['evap'].sum()*b.area),remainingWetM2=b.report(s.lake)['wetM2'],
                residual=float(worst))


def audit(p,z,wet):
    down=p.drainage(z)[0]
    b=Basins(p,z,down,wet)
    worst=0.
    for index in b.edges:
        t=b.trace(index)
        assert all(j in p.neighbors[i] for i,j in zip(t['path'],t['path'][1:]))
        v=b.curve(index)['volumeM3'][-1]
        worst=max(worst,abs(v-t['capacityM3'])/max(1,v))
    assert worst<1e-11
    # Deliberately saturate every leaf. This diagnostic is not planetary W.
    s=State.initial(np.zeros_like(z))
    s.land[(z>0)&(down<0)]=1.e9
    start=s.land.sum()
    out=b.route(s.lake,s.land,s.liquid)
    err=s.check(start)/start
    stats=b.report(s.lake)
    close(stats['lakeM3'],stats['capacityM3'])
    close(out.sum()*p.area,stats['oceanReturnKg'])
    # Build the terminal ledger independently from contiguous traced paths.
    last=np.zeros(z.size)
    for root in b.roots:
        t=b.trace(root)
        if z.flat[t['path'][-1]]<=0:
            last[t['path'][-1]]+=t['passedKg']
    close(last,out.ravel()*p.area)
    assert (z[out>0]<=0).all() and out.sum()>0
    drift=b.route(s.lake,s.land,s.liquid).sum()/s.lake.sum()
    assert drift<1.e-12
    return dict(pressureTest=stats,relativeResidual=float(err),curveWorst=float(worst),
                zeroFeedRoundoffShare=float(drift),checkedPaths=len(b.edges))


def archived(p,t,ref):
    seed=ref['seed']
    with np.load(t/'planet'/f'{seed}.npz') as raw:
        z,down,wet,land=[x.reshape(SHAPE) for x in
                         (raw['z'],raw['down'],raw['wetFraction'][-1],raw['film'][-1])]
        assert np.array_equal(down,p.drainage(z)[0]) and raw['area']==p.area
        assert np.array_equal(raw['neighbors'],p.neighbors)
        assert raw['seed']==seed
        share=float(land[(z>0)&(down<0)].sum()/land.sum())
        assert share==ref['closedFilmShare']
        assert np.argmax(land)==ref['filmMaximum']['cell'] and land.max()==ref['filmMaximum']['film'][-1]
        if seed==2027109451:
            assert land.argmax()==20148 and float(land.max())==108652.27582713072
            assert np.all(raw['temperature'][:,20148]>273.15)
    b=Basins(p,z,down,wet)
    j=int(land.argmax())
    node=b.leaf[j]
    lake=np.zeros_like(z)
    ocean=np.zeros_like(z)
    pulse=float(land.max())
    start=land.sum()
    out=b.route(lake,land,ocean)
    close(start,land.sum()+lake.sum()+ocean.sum())
    close(out,ocean)
    if seed==2027109451:
        close(lake.flat[20148],pulse)
    return dict(seed=seed,closedFilmShare=share,peakCell=j,peakFilmKgM2=pulse,
                peakCatchmentM2=float(b.frac[b.leaf==node].sum()*p.area),
                peakAfterKgM2=float(lake.flat[j]),peakOutlet=b.trace(node),peakCurve=b.curve(node),
                snapshotRepartition=b.report(lake),**audit(p,z,wet))


def run(d,t):
    p=Planet()
    control=json.loads((HERE.parent/'planetary/evidence/storage.json').read_text())
    old=[archived(p,t,k) for k in control]
    tests=fixtures(p)
    assert tests==fixtures(p)
    new=[]
    for i,k in enumerate(control):
        data=build(p,d,i)
        z=data['z']
        assert k['seed']==data['report']['seed']
        new.append(dict(seed=k['seed'],terrain=data['report']['z'],**audit(p,z,z<=0)))
    return dict(atlas1=old,fixtures=tests,exactFixtureReplay=True,atlas2=new)


if __name__=='__main__':
    print(json.dumps(run(*map(Path,sys.argv[1:])),indent=1,allow_nan=False))
