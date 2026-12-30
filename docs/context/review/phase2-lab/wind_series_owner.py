"""Retrieve a Phase 1 clock from its original weather stream. No read of strategy or admission."""
from pathlib import Path
import numpy as np
import sys,json
from wind_sphere import (PRIMARY,Planet,bind,cases,build,content,read,E,spatial,series,pack,save,
                        get,unpack,fingerprint,decode_material,FEATURE_NAMES)
from wind_pulse import VERSION,INDEX,COLUMNS,WIDTH,YEAR,LEVELS,calculate,moved,metrics
from wind_timing import summary,KEYS


def exposure(root,p,ref,t):
    n=ref['i']
    row=cases()[n][0][0][0]
    m,x,obs,_,tick,atlas,_=bind(p,root,row)
    grid=build(p,m,x,obs,atlas)
    assert (content(dict(ctx=grid))==ref['context'] and ref['law']==content(t)
        and m['seed']==ref['seed'] and fingerprint(m)==ref['origin'] and content(tick)==ref['clock']
        and ref['streams']==fingerprint(m['streams']) and ref['W']==fingerprint(m['W'])
        and m['streams']['macroGeographySeed']==ref['stream'] and len(m['streams'])==14)
    eta=spatial(ref['stream'],3,p.xyz,native=True)
    assert content(dict(eta=eta))==ref['innovations']
    flat=grid.reshape(-1,len(FEATURE_NAMES))
    ix,k=decode_material(t,flat)
    low,high=t['bands'][ix].transpose(1,0,2)
    gap=((flat<low)|(flat>high)).any(1).reshape(len(p.xyz),-1)
    del low,high
    wet=grid[:,0,0,7]==0
    assert (k.reshape(len(wet),-1)==np.where(wet,0,2)[:,None]).all()
    return grid,eta,wet,gap


def arm(t,grid,eta,gap,stamp,method):
    v=series(t,grid,eta,method)
    assert stamp['series']==content(dict(bins=v)) and stamp['signature']==content(pack(v,gap))
    values=(v+.5)*.1
    fields=calculate(values)
    for j,h in enumerate(LEVELS):
        assert np.array_equal(fields[:,2+j,6],(v>=round(h*10)).sum(1))
    return values,fields


def one(root,p,t,ref):
    s=ref['seed']
    base=root/ref['mode']/'bound'
    ctx,eta,wet,gap=exposure(root,p,ref,t)
    current,a=arm(t,ctx,eta,gap,ref['arms']['conditional'],'conditional')
    scrambled=calculate(moved(current))
    np.testing.assert_allclose(scrambled[:,:,6:],a[:,:,6:],atol=1.e-14,rtol=1.e-13)
    del current
    _,b=arm(t,ctx,eta,gap,ref['arms']['constant'],'constant')
    subset=np.arange(0,len(wet),131)
    assert np.array_equal(a[subset],calculate((series(t,ctx[subset],eta[subset],'conditional')+.5)*.1))
    coast=np.zeros(len(wet),bool)
    edge=wet[p.i]!=wet[p.j]
    coast[p.i[edge]]=True
    coast[p.j[edge]]=True
    pole=np.abs(np.sin(p.lat))>=np.sin(np.deg2rad(66.56))
    records=dict(conditional=a,constant=b,interleaved=scrambled)
    stats={}
    for name,ids in dict(water=wet,coast=wet&coast,polar=wet&pole,land=~wet).items():
        if not ids.any():
            stats[name]=None
            continue
        stats[name]={k:summary(v[ids],np.ones(ids.sum()))for k,v in records.items()}
    packet=dict(**records,land=~wet,outside=gap)
    path=base/f'{s}-pulse.npz'
    save(str(path),**packet)
    receipt=content(packet)
    assert receipt==content(unpack(path))
    head={k:ref[k]for k in ('i','seed','mode','origin','coordinates','law','context','clock','stream','innovations','W','streams')}
    print('sphere',s,stats['water']['conditional'][0]['levels'],file=sys.stderr,flush=True)
    return dict(**head,signatures={k:v['series']for k,v in ref['arms'].items()},fields=receipt,stats=stats)


if __name__=='__main__':
    root=Path(sys.argv[1])
    ids=list(map(int,sys.argv[2:])) or PRIMARY
    t=get(root)
    p=Planet()
    print(json.dumps(dict(version=VERSION,axes=INDEX,keys=KEYS,columns=COLUMNS,year=YEAR,width=WIDTH,limits=LEVELS,
        worlds=[one(root,p,t,k) for k in read(E/'wind-sphere.json') if k['i']in ids]),allow_nan=False,indent=1))
