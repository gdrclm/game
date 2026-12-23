"""Regenerate the driver and immutable surface, authenticate all bins and re-read event clocks."""
from pathlib import Path
import sys
import json
import numpy as np
from lab5 import PREVIOUS,LAB4,PRIOR
from run5 import prepare,label,Planet,signature,SHAPE,N,season_signature,events,mass,yearly
from proof4 import read,unpack,fingerprint,reject,season,PARTS,load as previous
from thermo import DAY,ZERO

FILES=PARTS+('-timing.npz',)


def verify_manifest(m,base):
    if any(m.get(k)!=v for k,v in base.items()):
        raise ValueError('world mismatch')
    if set(m)!=set(base)|{'seasons','fields','years','windows','events'}:
        raise ValueError('manifest keys')
    if len(m['seasons'])!=12 or len(m['years'])!=3:
        raise ValueError('time coverage')
    if m['flow']['maxCFL']>1 or m['forcing']['clock']!=base['forcing']['clock']:
        raise ValueError('CFL or calendar')
    if abs(m['geology']['waterErrorV'])>=1e-12 or max(
         m['geology']['maxRootError'],abs(m['geology']['error']))>1e-9:
        raise ValueError('material budget')


def verify_temps(m,driver,t,o):
    if (set(t)!={'warmSeconds','minK','maxK'} or season_signature(t)!=m['windows'] or
            not all(item.shape==(12,N) and np.isfinite(item).all() for item in t.values())):
        raise ValueError('warm window')
    expected=np.stack([q[0].t.ravel() for q in driver.pivots]*3)
    speed=np.stack([q[0].speed.ravel() for q in driver.pivots]*3)
    assert np.array_equal(o['windSpeed'],speed)
    assert np.allclose(expected,o['temperature'],atol=3e-13,rtol=0.)
    assert np.all((t['minK']<=expected+3e-13)&(t['maxK']>=expected-3e-13))
    # Symmetric changing intervals almost always have the same endpoints in reverse.
    # The number of warm steps follows from linear temperature interpolation, up to
    # roundoff at exactly the freezing boundary. Bound it directly by both endmembers.
    winter,summer=expected[0],expected[2]
    tol=3e-13
    for season in range(4):
        w=driver.calendar[season]
        a=w.min()
        b=w.max()
        endpoints=np.stack([winter+(summer-winter)*v for v in (a,b)])
        assert np.allclose(t['minK'][season],endpoints.min(0),atol=tol,rtol=0.)
        assert np.allclose(t['maxK'][season],endpoints.max(0),atol=tol,rtol=0.)
        ordered=np.sort(w)
        count=np.rint(t['warmSeconds'][season]/driver.dt)
        assert np.allclose(t['warmSeconds'][season],count*driver.dt,atol=1.e-8,rtol=0.)
        assert np.all((count>=0)&(count<=m['steps']))
        for eps in (-tol,tol):
            delta=summer-winter
            a=np.divide(ZERO+eps-winter,delta,out=np.zeros_like(delta),where=delta!=0)
            n=np.where(delta>0,len(w)-np.searchsorted(ordered,a,side='left'),
                 np.where(delta<0,np.searchsorted(ordered,a,side='right'),(winter>=ZERO+eps)*len(w)))
            assert np.all(count<=n) if eps<0 else np.all(count>=n)
    for v in t.values():
        assert np.array_equal(v,np.tile(v[:4],(3,1)))
    for k in ('streamDays','lakeDays'):
        assert np.all(o[k]<=t['warmSeconds']/DAY+1.e-8)


def open_run(p,d,q,s,method='cosine',refine=1,pin=None):
    stage=q/label(method,refine)
    base,state,clock,g,basin,schedule,x=prepare(p,d,s,method,refine)
    m=read(stage/f'{s}.json')
    verify_manifest(m,base)
    if pin is not None and fingerprint(m)!=pin:
        raise ValueError('unrecognized physical input')
    seen=unpack(stage/f'{s}-terrain.npz')
    if seen.keys()!=x.keys() or any(seen[k].dtype!=v.dtype or not np.array_equal(seen[k],v)
                                   for k,v in x.items()):
        raise ValueError('surface')
    o=unpack(stage/f'{s}-observations.npz')
    if not all(v.shape==(12,N) for v in o.values()):
        raise ValueError('mesh shape')
    assert np.array_equal(o['wetFraction'],(x['z']<=0)|(o['lake']>0))
    head=signature(state,g,clock)
    series=[]
    for k in range(12):
        series.append(season(m,o,k,head))
        head=m['seasons'][k]['end']
    assert [yearly(p,series,x['z'].reshape(SHAPE),year) for year in (1,2,3)]==m['years']
    mass(o)
    windows=unpack(stage/f'{s}-timing.npz')
    verify_temps(m,schedule,windows,o)
    bits=unpack(stage/f'{s}-weather.npz')['events']
    ticks=events(m,o,bits)
    return m,x,o,windows,bits,ticks,base,schedule


def compare(p,d,q,y,s,method,refine,replay=None):
    m,x,o,w,bits,ticks,base,schedule=open_run(p,d,q,s,method,refine)
    if replay:
        for ext in FILES:
            k=Path(m['mode'])/f'{s}{ext}'
            assert (q/k).read_bytes()==(replay/k).read_bytes(),k
    count=0
    for k,v in [('version',PREVIOUS),('W',{}),('seed',s^1),('streams',{}),('mode','fake'),('fields',None),
                ('seasons',m['seasons'][1:]),('forcing',{**m['forcing'],'clock':'stale'})]:
        if k=='fields':
            # Coverage is checked by season(), not the driver.
            reject(season,{**m,k:[]},o,0,m['seasons'][0]['start'])
        else:
            reject(verify_manifest,{**m,k:v},base)
        count+=1
    reject(verify_temps,m,schedule,{k:v for k,v in w.items() if k!='warmSeconds'},o)
    changed=o['rain'].copy()
    changed[0,0]=np.nextafter(changed[0,0],np.inf)
    reject(season,m,dict(o,rain=changed),0,m['seasons'][0]['start'])
    reject(season,m,o,0,'incorrect')
    reject(events,m,o,bits[:-1])
    broken=bits.copy()
    broken[0,0]^=1
    reject(events,m,o,broken)
    reject(season,m,{k:v for k,v in o.items() if k!='lake'},0,m['seasons'][0]['start'])
    count+=6
    peak=m['years'][-1]
    belt=(abs(p.lat)<np.pi/12)&(x['z']<=0)
    rain=o['precip'][8:].sum(0)
    facts=dict(seed=s,version=m['version'],mode=m['mode'],id=fingerprint(m),origin=m['staticHash'],
          clock=m['forcing'],events=ticks,negative=count,replay=bool(replay),last=peak,
          initial=m['seasons'][0]['start'],worst=max(a['worst'] for a in m['seasons']),
          channel=max(abs(e) for a in m['seasons'] for e in a['balances'].values()),maxCFL=m['flow']['maxCFL'],
          dry=float(np.mean(rain[belt]<1e-9)) if belt.any() else None,
          thermalRange=float(np.max(w['maxK']-w['minK'])),
          mixedDays=int(((w['warmSeconds'][:4]>0)&(w['warmSeconds'][:4]<90*DAY-.001)).sum()),
          snow=[v['snowMean'] for v in m['years']])
    if s in PRIOR:
        hist=next(i for i in read(LAB4/'evidence/verified.json') if i['seed']==s)
        old,f,a=previous(p,y,s,pinned=hist['identity'])
        assert all(m[key]==old[key] for key in ('geology','streams','W','mesh','regional','profile',
                    'area','support','levels','centres','staticHash'))
        assert facts['initial']==old['seasons'][0]['start']
        assert np.array_equal(o['windSpeed'],a['windSpeed'])
        assert np.allclose(o['temperature'],a['temperature'],rtol=0,atol=3.e-13)
        assert m['steps']==old['steps']*refine
        if refine==1:
            assert m['seasons'][0]==old['seasons'][0]
        if method=='legacy' and refine==1:
            assert m['seasons']==old['seasons'] and m['years']==old['years'] and m['events']==old['events']
            assert all(np.array_equal(o[k],v) for k,v in a.items())
        facts['previous']=hist['identity']
        facts['delta']={}
        for key in ('precip','rain','sublimation','evap','melt','runoff','streamDays','maxRate',
                    'snow','lake','saturation','temperature','windSpeed','condensation'):
            def data(arr):
                if key=='maxRate':
                    return arr[8:].max(0)
                if key in ('saturation','temperature','windSpeed'):
                    return arr[8:].mean(0)
                return arr[-1] if key in ('snow','lake') else arr[8:].sum(0)
            orig=data(a[key])
            diff=data(o[key])-orig
            facts['delta'][key]=dict(mean=float(diff.mean()),mae=float(abs(diff).mean()),max=float(abs(diff).max()),
                relative=float(abs(diff).sum()/abs(orig).sum()) if abs(orig).sum() else None)
    return facts


if __name__=='__main__':
    d,q,y=map(Path,sys.argv[1:4])
    method=sys.argv[4]
    refine=int(sys.argv[5])
    p=Planet()
    rep=q/'repeat' if '--repeat' in sys.argv else None
    results=[compare(p,d,q,y,int(s),method,refine,rep) for s in sys.argv[6:] if s!='--repeat']
    assert results
    print(json.dumps(results,indent=1,allow_nan=False))
