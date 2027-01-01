"""Authenticate the layer experiment at the observed intervals without simulating any world."""
from pathlib import Path
import json
import sys
import numpy as np
from air_record import FORMAT,fields_check,span,BLOCKS
from ledger5 import content,confirm_version
from transit import VERSION
from ground import read_solid
from simulation import inputs,digest,season_signature,yearly,SHAPE,N,Planet,DAY
from proof4 import fingerprint,mass,events,season,unpack,read
from precipitation import weighted
from roots import snapshot
from pin import KM

MODE='layer-2-16-1'


def verify(p,out,s,base=None,*,version=VERSION,mode=MODE):
    if base is None:
        base=out/mode
    tag=base/str(s)
    m=read(tag.with_suffix('.json'))
    proof=read(Path(str(tag)+'-chronology.json'))
    static,raw=read_solid(out,s)
    inp=inputs(s)
    if not (m['version']==version==m['forcing']['version'] and m['mode']==mode and
            m['seed']==s and m['origin']==fingerprint(static) and m['area']==p.area and
            m['mesh']==p.hash and m['streams']==inp['streams'] and m['W']==inp['W'] and
            m['profile']==inp['profileHash'] and len(m['seasons'])==12):
        raise ValueError('incompatible physical source')
    if not all(m[k]==static[k] for k in ('geology','centres','profile','streams','W')):
        raise ValueError('physical history')
    x,o,w,fields,atm=[unpack(str(tag)+'-'+key+'.npz') for key in
                      ('terrain','observations','timing','chronology','atmosphere')]
    if not (set(x)==set(raw)|{'down','basins'} and all(np.array_equal(x[k],v) for k,v in raw.items()) and
            m['staticHash']==season_signature(x) and m['windows']==season_signature(w) and
            m['support']==digest(x['z']) and m['measuredAtmosphere']==content(atm) and
            m['regional']==digest(x['fineIds'],x['fineZ'])):
        raise ValueError('modified physical history')
    n=m['steps']
    assert n==m['forcing']['steps'] and m['forcing']['seconds']==90*DAY/n
    assert (atm['blockWeight']==n).all() and atm['blockWeight'].shape==(4*BLOCKS,)
    assert all(v.shape==(12,N) for v in o.values())
    prev=m['seasons'][0]['start']
    series=[]
    for j in range(12):
        series.append(season(m,o,j,prev))
        prev=m['seasons'][j]['end']
    assert m['years']==[yearly(p,series,x['z'].reshape(SHAPE),y) for y in (1,2,3)]
    if mode.endswith('-ticks'):
        from duration import verify as check_activity
        check_activity(m,o)
    elif 'activityClock' in m:
        raise ValueError('incompatible duration format')
    mass(o)
    events(m,o,unpack(str(tag)+'-weather.npz')['events'])
    confirm_version(proof,fields,m,o,w,version,FORMAT)
    fields_check(atm,o)
    from condensable import VERSION as PROFILE
    if version not in (VERSION,PROFILE):
        from marine_column import check
        check(m,unpack(str(tag)+'-parts.npz'),atm)
    elif 'columnFields' in m or 'exchange' in m['forcing']:
        raise ValueError('unexpected vertical override')
    assert m['flow']['carrier']==m['forcing']['flow']
    assert m['flow']['maxCFL']<=7/8 and m['flow']['massResidual']<=1.e-11
    t=m['transport']
    assert t['ascents']==12*n*m['flow']['ascents'] and 0<=t['disjoint']<=t['ascents']
    assert len(t['proof'])==len(t['balance'])==12 and max(t['balance'])<1.e-10
    for total,low,wet,moment,full in t['proof']:
        assert 0<=8*low<=total and 0<=full<=total and 0<=wet<=total and moment>=0.
    return m,x,o,w,fields,atm,proof


def evaluate(o,x):
    z=x['z']
    r=o['precip'][8:].sum(0)
    k=int(r.argmax())
    return dict(**weighted(r,1.),peakCell=k,elevationKm=float(max(z[k],0.)*KM),
                peakRate=float(o['maxRate'][8:].max()),landMean=float(r[z>0].mean()),
                seaMean=float(r[z<=0].mean()),landCells=int((z>0).sum()),
                zeroCondensation=int((o['condensation'][8:].sum(0)==0).sum()),
                eventStarts=int(o['rain_onsets'][8:].sum()),
                annualSnowChange=float((o['snow'][11]-o['snow'][7]).mean()))


def summary(p,q,out,s,**kw):
    from roots import CONFIRMED
    m,x,o,w,fields,atm,proof=verify(p,out,s,**kw)
    old,y,obs,_,_=snapshot(p,q,s,tick=True)
    assert m['W']==old['W'] and m['streams']==old['streams']
    assert m['flow']['wind']==old['flow']['wind'] and np.array_equal(x['z']>0,y['z']>0)
    worst=max(v['worst'] for v in m['seasons'])
    return dict(seed=s,origin=fingerprint(m),surface=m['origin'],ledger=fingerprint(proof),
                reference=CONFIRMED[s]['origin'],version=m['version'],mode=m['mode'],steps=m['steps'],
                source=content(atm),old=evaluate(obs,y),current=evaluate(o,x),years=m['years'],
                cfl=m['flow']['maxCFL'],total=worst,
                phases=max(abs(b) for r in m['seasons'] for b in r['balances'].values()),
                carrier=max(m['transport']['balance']),ascents=m['transport']['ascents'],
                disjoint=m['transport']['disjoint'],changedSurface=int((x['z']!=y['z']).sum()),
                clock=content(fields),tcwv=[float(r.mean()) for r in atm['vapourKgM2']])


def rollback(out,s,mode=MODE,repeat='air-replay'):
    ref=out/mode
    repeated=out/repeat
    stem=str(s)
    for k in (stem+'.json',stem+'-chronology.json'):
        assert (ref/k).read_bytes()==(repeated/k).read_bytes()
    keys={}
    for k in ('terrain','observations','timing','chronology','atmosphere','weather'):
        tag=f'{stem}-{k}.npz'
        a,b=[unpack(path/tag) for path in (ref,repeated)]
        assert set(a)==set(b) and all(np.array_equal(a[key],value) for key,value in b.items())
        keys[k]=content(a)
    return dict(seed=s,receipt=fingerprint(read(ref/(stem+'.json'))),keys=keys)


def check_span():
    for n in (9,10,18,719):
        a=np.zeros((4*BLOCKS,4*n))
        for i in range(4*n):
            for k,t in span(i,n):
                a[k,i]+=t
        assert np.all(a.sum(0)==BLOCKS) and np.all(a.sum(1)==n)
        j=np.arange(4*BLOCKS)[:,None]*n
        t=np.arange(4*n)[None,:]*BLOCKS
        assert np.array_equal(a,np.maximum(0,np.minimum(j+n,t+BLOCKS)-np.maximum(j,t)))


if __name__=='__main__':
    check_span()
    q,out=map(Path,sys.argv[1:3])
    p=Planet()
    print(json.dumps([summary(p,q,out,int(s)) for s in sys.argv[3:]],indent=1))
