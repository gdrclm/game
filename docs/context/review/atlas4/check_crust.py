"""Predeclared paired trials, including local source suppression and restoration."""
from pathlib import Path
import json
import sys

import numpy as np

from settings import ROOTS
from pin import digest, KM
from sphere import N,Planet
from geology import REFERENCE, RHO, solve
from geology_check import jumps
from heritage import build, free, wind
from crust import movement, form, birth, inputs, balances
from processes import available, abrade, feed, G, TOTAL_MASS


def delta(z,reference):
    c = abs(z-reference)*KM
    return dict(meanKm=float(c.mean()),maxKm=float(c.max()),rmsKm=float(np.mean(c**2)**.5),
                maskChanges=int(((z>0)!=(reference>0)).sum()))


def controls(p):
    P = np.arange(0,4.1,.1)
    low,high = (available(P,u) for u in (1280.,1360.))
    assert np.all(high>=low) and high[0]>low[0] and high[-1]==0
    assert not available(P,900.).any()
    assert np.all(np.diff(high)<=0)
    for bad,t in ((np.array([np.nan]),1320.),(np.array([-1.]),1320.),(P,1500.)):
        try:
            available(bad,t)
        except ValueError:
            continue
        raise AssertionError('nonphysical source admitted')
    # An abradable shore needs sediment, a wet neighbour and incident energy.
    z = -np.ones(N)*.1
    k = 16384
    z[k] = .01
    a = np.zeros((N,12))
    a[:,6:] = 1
    air = np.broadcast_to(p.east[k]*4,(N,3))
    assert not abrade(p,z,a,air)[2]['erodedKg']
    a[k,:2] = [.02,.04]
    assert np.array_equal(abrade(p,z,a,air*0)[0],a)
    assert np.array_equal(abrade(p,z,a,air,0)[0],a)
    b,_,u = abrade(p,z,a,air)
    assert np.array_equal(b[:,6:],a[:,6:]) and np.allclose(b.sum(0),a.sum(0))
    assert 0<u['spentJ']<=u['waveJ']<=u['windJ']
    short,_,info = abrade(p,z,a,air,.01)
    assert 0<info['erodedKg']<u['erodedKg'] and info['energyLimited']>0
    assert np.array_equal(b,abrade(p,z,a,air)[0])
    assert not abrade(p,-np.ones(N),a,air)[2]['erodedKg']
    try:
        broken = a.copy()
        broken[k,1]=.001
        abrade(p,z,broken,air)
    except ValueError:
        pass
    else:
        raise AssertionError('floating solid accepted')
    return dict(invalidSources=3,stockless=True,noWind=True,noTime=True,noLand=True,badDensity=True,
                short=info,full=u,restored=True)


def trial(p,d,x,seed,i):
    inp = inputs(seed)
    base = birth(p,d,seed)
    a,q,parent,roots,field = base
    original = build(p,d,i)
    with np.load(x/'joint'/f'{seed}.npz') as ref:
        old = ref['z']
        assert np.array_equal(old,original['z'].ravel())
    g = form(p,inp,base)
    z,w = g.fields['z'],g.proof['W']
    new = g.fields
    assert g.proof['source']==original['report']['source']
    assert np.array_equal(new['moved'],original['moved'].ravel())
    assert np.array_equal(new['q'],original['q'].ravel())
    assert g.proof['W']==original['report']['W']
    join = abs(p.i%256-p.j%256)+abs(p.i//256-p.j//256)>1
    assert join.sum()==382
    def jump(z):
        return dict(joined=jumps(p,join,z,new['q'],new['owners']),
                    ordinary=jumps(p,~join,z,new['q'],new['owners']),pair81_174=float(abs(z[81]-z[174])*KM))
    # Hold stock, area, transport, W, wind and compensation fixed for mantle ablation.
    stages = {}
    for name,options in (('cold',dict(potential=900.)),('low',dict(potential=1280.)),
                         ('high',dict(potential=1360.)),('calm',dict(windScale=0.)),
                         ('still',dict(mode='still')),('rigid',dict(mode='rigid')),
                         ('halfStep',dict(steps=2)),('quarterStep',dict(steps=4))):
        s = form(p,inp,base,**options)
        assert s.proof['W']==w and s.proof['source']==g.proof['source']
        if name in ('still','rigid'):
            assert s.proof['mantle']['emplacedKg']==0 and abs(s.fields['uplift']).max()<1e-12
            if name=='still':
                assert np.array_equal(s.fields['moved'],new['quiet'])
        if name=='cold':
            assert not s.fields['meltDebit'].any() and np.array_equal(s.fields['before'],new['moved'])
        if name=='calm':
            assert np.array_equal(s.fields['z'],new['before']) and not s.fields['abrasion'].any()
        if name in ('cold','low','high','calm'):
            assert s.proof['motion']==g.proof['motion']
            assert np.array_equal(s.fields['moved'],new['moved'])
        stages[name] = dict(difference=delta(s.fields['z'],z),emplacedKg=s.proof['mantle']['emplacedKg'],
                             erodedKg=s.proof['coast']['erodedKg'],rootError=s.proof['maxRootError'],
                             z=s.proof['z'],cfl=s.proof['cfl'])
    assert stages['low']['emplacedKg']<g.proof['mantle']['emplacedKg']<=stages['high']['emplacedKg']
    # Detect a lost parcel. Invalid mechanism must not silently change the balance.
    corrupt = g.final.copy()
    corrupt[0,7] += 1
    try:
        balances(a,roots,g.motion,g.sediment,g.magma,corrupt)
    except AssertionError:
        pass
    else:
        raise AssertionError('unaccounted input')
    # At fixed surface replace one parcel's volcanic delivery only, preserve W and transport.
    centre = max(g.centres,key=lambda row:row['kg'])['peak']
    altered = g.magma.copy()
    altered[centre] = 0.
    raw = g.motion@a+altered
    isolated = free(raw)-REFERENCE/KM
    diff = isolated-(free(g.motion@a+g.magma)-REFERENCE/KM)
    assert np.flatnonzero(diff).tolist()==[centre] and diff[centre]<0
    local,_ = solve(isolated,w)
    before = new['before']
    assert local[centre]<before[centre]
    # Same mass-weighted mantle cap with a doubled number of pressure intervals.
    top = (g.motion@a)[:,1::2].sum(1)*TOTAL_MASS*G/1e9
    fine = available(top,1320.,4096)
    assert abs(fine-new['meltStock']).max()/fine.max()<1.e-5
    # Demonstrate depletion risk for the source itself, independent of contact geometry.
    hot = available(top,1360.)
    assert np.any(hot>new['meltStock'])
    diffusion = []
    for n in (1,2,4):
        _,m,_,_,_,cfl = movement(p,inp['motion'],'rigid',n)
        tracer = m@q
        assert abs(tracer.sum()-q.sum())<1e-9
        diffusion.append(dict(steps=n,cfl=cfl,relativeLoss=float(1-tracer.var()/q.var()),
                              falseStrain=float(abs(m.sum(1).A1-1).max())))
    assert form(p,inp,base).proof==g.proof
    return dict(seed=seed,proof=g.proof,contrastToAtlas3=delta(z,old),Atlas3=jump(old),Atlas4=jump(z),
                moved=delta(new['moved'],new['quiet']),magmatic=delta(before,new['moved']),
                surf=delta(z,before),interventions=stages,rigidDiffusion=diffusion,
                pressureRefinementMaxKgM2=float(abs(fine-new['meltStock']).max()),
                sourceRemoval=dict(peak=centre,deltaFreeKm=float(diff[centre]*KM),
                                    wetResponse=delta(local,before)),restored=True,unaccountedInputRejected=True)


if __name__=='__main__':
    p = Planet()
    trials = []
    check = controls(p)
    for i,seed in enumerate(ROOTS):
        trials.append(trial(p,Path(sys.argv[1]),Path(sys.argv[2]),seed,i))
        print(seed,'ok',file=sys.stderr)
    print(json.dumps(dict(controls=check,trials=trials),indent=1,allow_nan=False))
