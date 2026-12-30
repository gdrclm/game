"""Evaluate the material-specific conditional law without introducing a second weather seed."""
import numpy as np
from pathlib import Path
import sys,json
from scipy.special import ndtr
from weather_archive import SURFACE_CHECK
from memory_events import compare,source,centers,SITES,SLOTS,E,content,read,spatial,autoregress,path
from wind_material import get,decode_material,FEATURE_NAMES,VERSION,WIDTH,draw,ANNUAL,KINDS
from wind_memory import retrieve
from memory_events import response


def ranks(tab,x,noise,method):
    groups,types=decode_material(tab,x)
    if noise.shape[1]!=SLOTS or len(groups)!=len(noise)*ANNUAL:
        raise ValueError('calendar')
    h=types.reshape(-1,ANNUAL)
    if not (h==h[:,0:1]).all():
        raise ValueError('unexpected surface change')
    if method=='constant':
        z=autoregress(noise,read(E/'synoptic-cov.json')['lags']['1'])
    elif method=='conditional':
        z=path(noise,tab['rho'][groups].reshape(-1,ANNUAL),tab['across'][h[:,0]])
    else:
        raise ValueError('unknown memory scheme')
    return groups,ndtr(z.reshape(-1,WIDTH))


def sample(tab,x,noise,method='conditional'):
    group,p=ranks(tab,x,noise,method)
    return draw(tab,group,p)


def signal(tab,x):
    group,kind=decode_material(tab,x)
    low,high=tab['bands'][group].transpose(1,0,2)
    outside=(x<low)|(x>high)
    return {name:dict(blocks=int(len(a)),n=int(outside[a].any(1).sum()),
            low=int(tab['count'][group[a]].min()),regions=len(np.unique(group[a])),
            limits=outside[a].sum(0).tolist())
            for j,name in enumerate(KINDS) if len(a:=np.flatnonzero(kind==j))}


def run(root,table,year):
    if year not in (2017,2015,2018,2021,SURFACE_CHECK):
        raise ValueError('year reserved')
    a=source(root,year)
    seed=read(E/'wind3.json')['seed']
    xyz,w=centers(SITES)
    eta=spatial(seed,year,xyz)
    x=a['x'].reshape(-1,len(FEATURE_NAMES))
    held=year==SURFACE_CHECK
    stats=dict(version=VERSION,year=year,blind=held,seed=seed,source=content(a),noise=content(dict(eta=eta)),
          law=content(table),support=signal(table,x),fingerprints={},arms=dict(observed=compare(a,a['speed'])))
    if not held:
        prior=next(k for k in read(E/'memory-events.json') if k['year']==year)
        assert all(prior[k]==stats[k] for k in ('seed','source','noise'))
        assert prior['arms']['observed']==stats['arms']['observed']
    tests={}
    if held:
        t,tab=retrieve(root)
        fixed=autoregress(eta,read(E/'synoptic-cov.json')['lags']['1'])
        for typ in ('all','present','sufficient'):
            for tag,z in [('same',fixed),('memory',None)]:
                tests[typ+'-'+tag]=response(t,tab,x,eta,typ,z)
    tests['material-same']=sample(table,x,eta,'constant')
    tests['material-memory']=sample(table,x,eta,'conditional')
    for key,v in tests.items():
        stats['fingerprints'][key]=content(dict(series=v))
        arms=stats['arms'][key]=compare(a,v)
        print(year,key,[(k,round(arms[k][0]['starts'],3),round(arms[k][0]['duration'] or 0,2)) for k in
            ('water','coast','polar','land')],file=sys.stderr,flush=True)
    return stats


if __name__=='__main__':
    root=Path(sys.argv[1])
    table=get(root)
    years=list(map(int,sys.argv[2:])) or [2017,2015,2018,2021]
    print(json.dumps([run(root,table,year) for year in years],indent=1,allow_nan=False))
