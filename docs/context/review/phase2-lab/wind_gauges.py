"""Test the observation operator independently from the response, geography and admission."""
from pathlib import Path
import numpy as np
import sys,json
from weather import columns
from weather_archive import SITES,source,FEATURE_NAMES
from synoptic_cov import centers
from wind_material import get,decode_material
from wind_sphere import E,read,content,PRIMARY,cases,build,bind,Planet,LEVELS
from simulation import inputs

VERSION='lab-wind-gauge-check-1'


def gauges(lat,lon,src):
    # Annual reference pressure from the very same hydrostatic column; no weather perturbation.
    thermal=(1-(abs(lat)/(np.pi/2))**1.18).reshape(-1,1)
    z=np.zeros_like(thermal)
    _,levels=columns(z,thermal,z)
    x=np.rint(255*(.5+lon/(2*np.pi))).astype(int)
    y=np.rint(127*(.5-lat/np.pi)).astype(int)
    ids=x+256*y
    if not ((ids>=0)&(ids<256*128)).all():
        raise ValueError('bad chart')
    speed=5*np.asarray(src['wind']['magnitudeValues'])[ids]
    return np.stack((levels[0].p.ravel(),speed),1)


def stats(t,x,w,target=None):
    rows=x.reshape(-1,len(FEATURE_NAMES))
    label,kind=decode_material(t,rows)
    lo,hi=t['bands'][label].transpose(1,0,2)
    gap=(rows<lo)|(rows>hi)
    failed=gap.any(1)
    single=(gap.sum(1)==1)
    surface=np.repeat(w,36)
    assert len(surface)==len(gap)
    weights=surface/surface.sum()
    # Speed bins are decimetres and thresholds are aligned bin edges.
    observed=(target.reshape(len(rows),-1) if target is not None else None)
    data={}
    for k,name in enumerate(('water','mixed','land')):
        take=kind==k
        if not take.any():
            continue
        indices=np.flatnonzero(take)
        entry=weights[take]
        prob=entry/entry.sum()
        hits=label[take]
        values=rows[take]
        distribution=np.bincount(hits,weights=prob)
        exceed=[]
        for v in LEVELS:
            est=(1-t['cdf'][hits,int(round(v*10))-1])*1440
            notes=dict(meanSlots=float(prob@est))
            if observed is not None:
                actual=np.mean(observed[take]>=v,axis=1)*1440
                yearly=(est-actual).reshape(-1,36).mean(1)
                notes.update(reference=float(prob@actual),mae=float(abs(yearly)@prob.reshape(-1,36).sum(1)))
            exceed.append(notes)
        data[name]=dict(blocks=int(len(indices)),area=float(entry.sum()),groups=int(np.sum(distribution>0)),
            dominant=float(distribution.max()),outside=float(prob@failed[take]),off=gap[take].sum(0).tolist(),
            sole=gap[take&single].sum(0).tolist(),span=np.stack([values.min(0),values.max(0)]).tolist(),
            centers=(prob@values).tolist(),targets=exceed)
    return data


def diagnose(root):
    t=get(root)
    p=Planet()
    actual=[]
    for k in PRIMARY:
        z=cases()[k][0][0][0]
        m,x,o,_,q,atlas,_=bind(p,root,z)
        src=inputs(m['seed'])
        reference=gauges(p.lat,np.arctan2(p.xyz[:,1],p.xyz[:,0]),src)
        ctx=build(p,m,x,o,atlas)
        fixed=next(r for r in read(E/'wind-sphere.json') if r['i']==k)
        assert content(dict(ctx=ctx))==fixed['context']
        np.testing.assert_allclose(ctx[...,2:4],np.broadcast_to(reference[:,None,None,:],ctx[...,2:4].shape),
                                   atol=1e-10,rtol=1e-13)
        report=stats(t,ctx,np.ones(len(p.xyz)))
        for k0,record in report.items():
            assert record['off']==fixed['bands'][k0]['limits']
        actual.append(dict(seed=m['seed'],climate=fixed['context'],report=report))
        print(m['seed'],[(k,v['dominant'])for k,v in report.items()],file=sys.stderr,flush=True)
    loc,weight=centers(SITES)
    lat=np.arcsin(loc[:,2])
    lon=np.arctan2(loc[:,1],loc[:,0])
    # Registered first root, applied once to the archived grid. No Earth geometry in a new world.
    src=inputs(actual[0]['seed'])
    fields=gauges(lat,lon,src)
    trials=[]
    for y in (2014,2017,2015,2018,2021):
        a=source(root,y)
        d=a['dry']
        out={}
        for tag,overrides in [('archive',()),('staticPressure',(2,)),('staticVector',(3,)),('both',(2,3))]:
            x=a['x'].copy()
            for j in overrides:
                x[...,j]=fields[:,j-2,None,None]
            out[tag]=stats(t,x,weight,a['speed'])
        polar=abs(lat)>=np.deg2rad(66.56)
        geom={k:dict(n=int(h.sum()),area=float(weight[h].sum()/weight.sum()),
             polarFraction=float(weight[h&polar].sum()/weight[h].sum()))
             for k,h in [('dry',d==1),('wet',d==0),('fractional',(d>0)&(d<1)),
                         ('majorityDry',d>=.5),('nearDry',(d>=1-np.finfo(np.float32).eps)&(d<1))] if h.any()}
        assert content(a)==next(row for row in read(E/('surface-independent.json' if y==2014 else 'surface-events.json'))
                       if row['year']==y)['source']
        trials.append(dict(year=y,hash=content(a),geometry=geom,arms=out))
        print(y,[(tag,v['water']['outside'],v['land']['outside'])for tag,v in out.items()],file=sys.stderr,flush=True)
    return dict(version=VERSION,model=content(t),reference=actual[0]['seed'],fields=FEATURE_NAMES,actual=actual,trials=trials)


if __name__=='__main__':
    print(json.dumps(diagnose(Path(sys.argv[1])),indent=1,allow_nan=False))
