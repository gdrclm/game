"""Annual background at actual coordinates. No storm event or navigation forecast is inferred here."""
from pathlib import Path
import numpy as np
import sys
import json
from bearing_source import sources,E,read,content,unpack,Planet,stored_clock,put,received,require
from wind_parent import receipt,law,moments,decode
from wind_native import build
from background import opened
from physical_access import bind
from bands4 import inputs
from weather_basin import geometry,footprint
from local5 import FIELDS

VERSION='lab-spherical-weather-1'
PRIMARY=(0,1,2,5,6,7,8,9)


def initial():
    a,b=read(E/'marine-effect.json')
    z=a['arms']
    info=(a['base'],b['base'],a['finerBase'],z[0],b['arms'][0],*z[1:])
    cases=sources()
    seals=read(E/'bearing-source.json')
    return {i:(cases[i],seals[i],entry) for i,entry in zip(PRIMARY,info,strict=True)}


def weights(out):
    t=law(out)
    h,_=moments(out,t)
    bank=receipt(out,t,h)
    return t,h,bank


def checked(a,data,ref,fit,dry):
    t,h,bank=fit
    require(content(data)==ref['load'] and content(dict(ctx=a))==ref['signature'] and
            content(h)==ref['mechanical'] and content(t)==ref['formula'],'unconfirmed wind history')
    ids=data['leaf']
    require(ids.shape==a.shape[:3] and np.array_equal(data['peak'],h['peak'][ids]),'unsupported peak load')
    peak=np.where(dry[:,None,None],bank['bank'][ids],bank['sea'][ids])
    require(np.array_equal(peak[~data['missing']],data['peak'][~data['missing']]),'wrong surface')
    require(np.isfinite(peak).all() and np.all((peak>=0)&(peak<=1)),'peak outside support')
    # A test of boundary traversal. Do not use substituted coordinates in the actual field.
    lat=a[...,4]
    polar=(lat<t['low'][4])|(lat>t['high'][4])
    require(np.all(data['outside'][polar]),'missing boundary flag')
    points=a[polar].copy()
    check=[]
    if len(points):
        for val in (np.clip(points[:,4],t['low'][4],t['high'][4]),np.sign(points[:,4])):
            points[:,4]=val
            check.append(int((decode(t,points)!=ids[polar]).sum()))
    risk=data['missing']|data['outside']
    bysite=[]
    for j in np.flatnonzero(data['missing'].any((1,2))):
        for k in np.unique(ids[j][data['missing'][j]]):
            side='bank' if dry[j] else 'sea'
            bysite.append(dict(site=int(j),surface=side,leaf=int(k),count=int((ids[j]==k).sum()),
                old=float(h['peak'][k]),updated=float(bank[side][k]),donors=int(bank[side+'Size'][k]),
                ascents=int(bank[side+'Levels'][k])))
    s=dict(gaps=bysite,polar=int(polar.sum()),edgeTest=check,missing=int(data['missing'].sum()),
           outside=int(data['outside'].sum()),offLeaf=int(data['offLeaf'].sum()),
           polarWater=int(polar[~dry].sum()),risk=int(risk.sum()),sites=int(risk.any((1,2)).sum()),
           stormReference=ref['load'],support=content(bank))
    mean=peak.mean((1,2))
    bounds=[[int(i),float(peak[i][~risk[i]].sum()/36),float((peak[i][~risk[i]].sum()+risk[i].sum())/36)]
            for i in np.flatnonzero(risk.any((1,2)))]
    return peak,mean,bounds,s


def coastline(raw,grid,bearing,profile,coord):
    a,b=bearing['pairs'].T//64
    require(np.array_equal(np.column_stack((a,b)),grid['contacts'][grid['link'],:2]),'coastal pair mismatch')
    rows=[]
    covered=np.zeros(len(a),int)
    for v,w in zip(raw['coastContacts'],profile['entries'],strict=True):
        j=np.array(v['rows'])
        np.add.at(covered,j,1)
        km=bearing['km'][j]
        require(w['coastalNodeId']==v['coastalNodeId'] and np.isclose(km.sum(),w['km']) and
                np.all(coord['body'][a[j]]==w['area']) and np.all(coord['sea'][b[j]]==coord['sea'][w['bank']['water']]),
                'unrelated shore')
        pair,mapping=np.unique(np.column_stack((a[j],b[j])),return_inverse=True,axis=0)
        weights=np.bincount(mapping.ravel(),weights=km)
        rows.append(dict(id=w['coastalNodeId'],faces=[[int(x),int(y),float(dist)] for (x,y),dist in
                     zip(pair,weights,strict=True)]))
    require((covered==1).all(),'shoreline partition')
    return rows


def envelope(p,x,o,local,grid,forms):
    fields=inputs(p,x,o)
    require(np.array_equal(local['band'],grid['climate']),'stale climate')
    cycle=local['value'][:,FIELDS.index('environmentalCycleClarity')]
    dry=np.flatnonzero(x['z']>0)
    q=np.stack((np.clip(.5+x['z'],0,1),fields['temperature'],fields['humidity'],
                fields['seasonality'],cycle),axis=-1)
    require(np.isfinite(q).all() and np.all((q>=0)&(q<=1)),'dry climate support')
    return [[int(j),int(forms['wet'][j]),int(forms['open'][j]),*q[j].tolist()] for j in dry]


def make(out,p,index,item,fit,width,cache):
    (row,env,shores,physics),q,ref=item
    m,x,obs,_,tick,atlas,_=bind(p,out,row)
    s=m['seed']
    require(s==ref['seed']==q['seed'] and row['origin']==ref['origin']==q['origin']==env['origin']
            and m['mode']==ref['calendar']==q['mode'] and q['profiles']==physics['sha']
            and q['coast']==shores['sha'] and q['clock']==row['clock'],'mixed state')
    base,packet,g,bank,coord=stored_clock(out,shores,env)
    profile=received(base,s,'bearing',q['sha'])
    bearing=unpack(base/f'{s}-bearing.npz')
    require(q['measure']==content(bearing) and np.array_equal(bearing['pairs'],bank['pairs']),'shore length')
    local=unpack(base/f'{s}-local.npz')
    require(content(local)==env['local'],'climate')
    data=unpack(base.parent/f'{s}-wind-load.npz')
    a=build(p,m,x,obs,atlas)
    dry=x['z']>0
    peak,mean,bounds,check=checked(a,data,ref,fit,dry)
    wet=opened(tick['tick'],row['steps']).transpose(2,0,1)/row['steps']
    assert np.all(wet[dry]==0)
    key=(row['surface'],content(dict(sea=coord['sea'])))
    if key not in cache:
        cache[key]=geometry(p,x,coord['sea'],width)
    shapes=cache[key]
    faces=coastline(packet,g,bearing,profile,coord)
    require(abs(sum(t[2] for v in faces for t in v['faces'])-shapes['summary']['km'])<1.e-6,'shore budget')
    land=envelope(p,x,obs,local,coord,shapes)
    fields=dict(version=VERSION,seed=s,origin=row['origin'],mode=m['mode'],bearing=q['sha'],
             ground=row['surface'],clock=row['clock'],state=env['input'],coordinates=env['coordinates'],
             observations=env['local'],wind=ref['load'],context=ref['signature'],law=ref['formula'],
             statistics=ref['mechanical'],parent=check['support'])
    doc=dict(**fields,storm=mean.tolist(),bounds=bounds,land=land,basins=shapes['rows'],contacts=faces)
    seal=put(base/f'{s}-weather.json',doc)
    print(index,s,m['mode'],len(faces),len(bounds),check['missing'],check['edgeTest'],file=sys.stderr,flush=True)
    return dict(**fields,sha=seal,i=index,profile=shapes['summary'],support=check,faces=len(faces),
                total=mean.size,landMean=float(mean[dry].mean()),seaMean=float(mean[~dry].mean()),
                duringOpening=float(np.average(peak,weights=wet)),closed=int((wet[~dry]==0).sum()))


def transfer(out,items,ids):
    p=Planet()
    fit=weights(out)
    width=footprint(p)
    cache={}
    return [make(out,p,i,items[i],fit,width,cache) for i in ids]


if __name__=='__main__':
    out=Path(sys.argv[1])
    ids=list(map(int,sys.argv[2:])) or PRIMARY
    print(json.dumps(transfer(out,initial(),ids),indent=1,allow_nan=False))
