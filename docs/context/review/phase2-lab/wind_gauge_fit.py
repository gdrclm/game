"""Evaluate consistency of the observation operator while leaving the source field unchanged."""
from pathlib import Path
import numpy as np
import sys,json
from wind_material import fit,unpack,get
from wind_gauges import gauges,stats,Planet,PRIMARY,inputs,E,read,content,source,centers,SITES,cases,build,bind
from surface_events import sample,spatial,compare
from weather_archive import FEATURE_NAMES

VERSION='lab-wind-same-gauge-1'
SCHEMES={'pressure':(2,),'vector':(3,),'both':(2,3)}


def field():
    loc,w=centers(SITES)
    lat=np.arcsin(loc[:,2])
    lon=np.arctan2(loc[:,1],loc[:,0])
    rows=[gauges(lat,lon,inputs(r['seed'])) for r in read(E/'wind-sphere.json')]
    assert len(rows)==4 and all(np.array_equal(rows[0],z) for z in rows)
    # The code owner uses latitude for the magnitude. Direction is not an input here.
    assert np.array_equal(rows[0],gauges(lat,-lon,inputs(read(E/'wind-sphere.json')[1]['seed'])))
    return rows[0]


def matched(original,g,tag):
    a=original.copy()
    for j in SCHEMES[tag]:
        a[...,j]=g[:,j-2,None,None]
    return a


def train(root):
    g=field()
    result={}
    for tag in SCHEMES:
        def edit(x):
            return matched(x,g,tag)
        report=fit(root,transform=edit,filename='train-'+tag+'.npz',version=VERSION)
        result[tag]=report
        print(tag,report['hash'],file=sys.stderr,flush=True)
    return dict(version=VERSION,gauge=content(dict(level=g)),targets=result)


def check(root):
    storage=read(E/'wind-gauge-fit.json')
    g=field()
    assert storage['gauge']==content(dict(level=g)) and storage['version']==VERSION
    tables={}
    for tag in SCHEMES:
        a=unpack(root/('train-'+tag+'.npz'))
        stamp=storage['targets'][tag]
        assert stamp['version']==VERSION and stamp['train']==read(E/'wind-material.json')['train']
        assert stamp['hash']==content(a) and stamp['features']==list(FEATURE_NAMES)
        tables[tag]=a
    return tables,g


def test(root):
    tables,g=check(root)
    baseline=read(E/'wind-gauges.json')
    location,w=centers(SITES)
    actual=[]
    p=Planet()
    for k in PRIMARY:
        z=cases()[k][0][0][0]
        m,x,o,_,q,atlas,_=bind(p,root,z)
        ref=next(r for r in baseline['actual'] if r['seed']==m['seed'])
        src=build(p,m,x,o,atlas)
        assert content(dict(ctx=src))==ref['climate']
        reports={tag:stats(t,src,np.ones(len(p.xyz))) for tag,t in tables.items()}
        actual.append(dict(seed=m['seed'],climate=ref['climate'],arms=reports))
        print(m['seed'],[(k,round(v['water']['outside'],3),round(v['land']['outside'],3))for k,v in reports.items()],file=sys.stderr,flush=True)
    trials=[]
    seed=read(E/'wind3.json')['seed']
    for row in baseline['trials']:
        year=row['year']
        a=source(root,year)
        assert content(a)==row['hash']
        eta=spatial(seed,year,location)
        ref=next(v for v in read(E/('surface-independent.json' if year==2014 else 'surface-events.json')) if v['year']==year)
        assert content(dict(eta=eta))==ref['noise']
        arms={}
        for tag,t in tables.items():
            src=matched(a['x'],g,tag)
            v=sample(t,src.reshape(-1,len(FEATURE_NAMES)),eta)
            arms[tag]=dict(stats=stats(t,src,w,a['speed']),realization=content(dict(series=v)),episodes=compare(a,v))
        trials.append(dict(year=year,hash=row['hash'],noise=ref['noise'],arms=arms))
        print(year,[(k,round(v['episodes']['water'][0]['starts'],3),round(v['episodes']['land'][0]['starts'],3))for k,v in arms.items()],file=sys.stderr,flush=True)
    return dict(version=VERSION,actual=actual,trials=trials)


if __name__=='__main__':
    args={'train':train,'test':test}
    print(json.dumps(args[sys.argv[2]](Path(sys.argv[1])),indent=1,allow_nan=False))
