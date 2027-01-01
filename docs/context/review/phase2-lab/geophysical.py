"""Freeze a reproducible projection of contact, rock and supply measurements for the JS owners."""
from hashlib import sha256
from pathlib import Path
import sys
import json
import numpy as np
from roots import ALL,snapshot
from sphere import Planet,N
from water_support import read_geometry
from seeds import inputs
from pin import KM,digest
from geology import plates,face_axes,transfer,REFERENCE,DISTANCE
from terrain4 import extent,refs,split
from curved4 import lambert

VERSION='lab-geological-measurements-1'


def verify_motion(p,x,drivers,proof):
    owners,omega=plates(p,drivers)
    _,strain,gap,shear,cfl=transfer(p,face_axes(p),owners,omega)
    if not (proof['mode']=='observed' and proof['steps']==1 and proof['cfl']==cfl
        and digest(gap)==proof['gap'] and digest(shear)==proof['shear']
        and np.array_equal(owners,x['owners']) and np.array_equal(gap,x['gap'])
        and np.array_equal(shear,x['shear']) and np.array_equal(strain,x['strain'])):
        raise ValueError('incompatible motion')
    contacts=np.flatnonzero(owners[p.i]!=owners[p.j])
    u=p.i[contacts]
    v=p.j[contacts]
    assert np.all((x['q']>=0)&(x['q']<=1))
    # Independent closure from the signed normal displacement on the half faces.
    compression=np.bincount(np.r_[u,v],np.tile(-gap[contacts]*p.length[contacts],2),minlength=N)
    delta=0.5*compression*DISTANCE/p.area
    assert np.allclose(delta,strain,rtol=0.,atol=1.e-12)
    carrier=x['bed']+REFERENCE/KM
    assert carrier.min()>0 and np.allclose(carrier*strain,x['uplift'],rtol=0,atol=2.e-15)
    faces=[[int(e),int(a),int(b),int(owners[a]),int(owners[b]),float(p.length[e]),
            float(gap[e]),float(shear[e]),float(x['q'][a]),float(x['q'][b])]
           for e,a,b in zip(contacts,u,v,strict=True)]
    if 'oceanShare' in x:
        for record in faces:
            record.extend([float(x['oceanShare'][record[j]]) for j in (1,2)])
    data=[]
    for i,r in enumerate(drivers):
        mask=owners==i
        d=x['uplift'][mask]*KM*1000
        reference=carrier[mask]*KM*1000
        assert np.min(reference+d)>0
        data.append(dict(plate=r['plateId'],cells=int(mask.sum()),centre=r['seedPoint'],drift=r['magnitude'],
             supportM3=float(reference.sum()*p.area),liftM3=float(np.maximum(d,0.).sum()*p.area),
             lossM3=float(-np.minimum(d,0.).sum()*p.area),endM3=float((reference+d).sum()*p.area),
             oceanCells=int(np.sum(x['q'][mask]<=.5)),strainAreaM2=float(strain[mask].sum()*p.area)))
    return dict(intervalM=DISTANCE,faces=faces,plates=data)


def verify_melt(x,reference):
    strain=x['strain']
    q=x['q']
    ocean=x['oceanShare'] if 'oceanShare' in x else 1.-q
    if not (np.all((ocean>=0)&(ocean<=1)) and np.allclose(q+ocean,1.,rtol=0.,atol=2.e-15)):
        raise ValueError('bad share')
    op=np.where(strain< -1.e-12,-strain,0)*ocean
    mass=np.minimum(x['meltStock'],reference)*op
    assert np.isfinite(mass).all() and reference>0
    assert np.all((op>=0)&(op<=1)) and np.array_equal(op,x['opening'])
    assert np.all((x['meltDebit']>=0)&(x['meltDebit']<=x['meltStock']))
    assert np.allclose(mass,x['meltDebit'],atol=0,rtol=2.e-14)
    assert np.array_equal(mass>0,x['igneous']>0)
    return op


def sources(p,x,m,rock,drivers):
    ledger=m['geology']['mantle']
    ref=ledger['referenceKgM2']
    op=verify_melt(x,ref)
    debit=x['meltDebit']
    stock=x['meltStock']
    active=debit>0
    components=split(p,(),active)
    zones=[]
    covered=np.zeros(N,bool)
    for f in m['centres']:
        peak=f['peak']
        ids=np.flatnonzero(x['feedZone']==x['feedZone'][peak])
        assert active[peak] and not covered[ids].any() and len(ids)==f['count']
        assert np.array_equal(ids,np.flatnonzero(components==components[peak]))
        assert ids[debit[ids].argmax()]==peak and f['maxKgM2']==debit[peak]
        assert f['id']==f'feed/{peak}' and np.isclose(debit[ids].sum()*p.area,f['kg'],rtol=1.e-13)
        covered[ids]=True
        rr=refs('relief',rock[ids])
        pl=sorted({drivers[x['owners'][j]]['plateId'] for j in ids})
        spread,method=extent(p,ids)
        if spread is None:
            spread=lambert(p,ids)['ratio']
            method='spherical_rim'
        zones.append(dict(id=f['id'],relief=rr,plates=pl,peak=peak,kg=f['kg'],coverage=spread,
                 method=method,records=[[int(j),int(rock[j]),float(stock[j]),float(op[j]),float(debit[j])]
                                        for j in ids]))
    assert np.array_equal(covered,active)
    assert ledger['active']==int(covered.sum()) and ledger['centres']==len(zones)
    assert np.isclose(sum(f['kg'] for f in zones),ledger['emplacedKg'],rtol=1.e-13)
    assert np.isclose((stock-debit).sum()*p.area,ledger['remnantKg'],rtol=1.e-13)
    assert np.isclose(stock.sum()*p.area,ledger['availableKg'],rtol=1.e-13)
    return zones


def derive(p,x,m,coord,drivers):
    assert np.array_equal(coord['rock'],split(p,(x['owners'],x['z']>0)))
    proof=m['geology']
    if ('classTransfer' in proof)!=('oceanShare' in x):
        raise ValueError('incompatible material source')
    if 'oceanShare' in x and digest(x['q'],x['oceanShare'])!=proof['classTransfer']:
        raise ValueError('altered material source')
    measured=verify_motion(p,x,drivers,proof)
    zones=sources(p,x,m,coord['rock'],drivers)
    return dict(version=VERSION,seed=m['seed'],areaM2=float(p.area),macro=m['streams']['macroGeographySeed'],
              mantle=proof['mantle'],drift=measured,zones=zones)


def readout(p,q,out,s):
    from roots import CONFIRMED
    m,x,obs,w=snapshot(p,q,s)
    data,coord=read_geometry(q,s)
    src=inputs(s)
    assert src['streams']==m['streams']==data['streams'] and src['macroSeed']==data['groups']['macroSeed']
    body=derive(p,x,m,coord,src['motion'])
    cert=CONFIRMED[s]
    body.update(origin=cert['origin'],areaKeys=data['coordinates'])
    assert len(body['zones'])==len(data['groups']['volcanicZones'])
    checks=0
    if s in ALL[:2]:
        for key in ['strain','owners','shear','gap','uplift','meltDebit','opening','igneous']:
            changed=dict(x)
            idx=int(np.argmax(np.abs(x[key])))
            changed[key]=x[key].copy()
            changed[key][idx]=0 if changed[key][idx]!=0 else 1
            try:
                derive(p,changed,m,coord,src['motion'])
            except (AssertionError,ValueError):
                checks+=1
                continue
            raise AssertionError('mutation undetected '+key)
        restored=derive(p,x,m,coord,src['motion'])
        assert all(restored[k]==body[k] for k in restored)
    encoded=json.dumps(body,allow_nan=False,separators=(',',':')).encode()
    (out/f'{s}-geology.json').write_bytes(encoded)
    print(s,len(body['drift']['faces']),len(body['zones']),checks,file=sys.stderr,flush=True)
    return dict(seed=s,origin=body['origin'],coordinates=body['areaKeys'],sha=sha256(encoded).hexdigest(),
         plates=len(body['drift']['plates']),contacts=len(body['drift']['faces']),active=body['mantle']['active'],
         sources=len(body['zones']),inputMutations=checks)


if __name__=='__main__':
    q,out=map(Path,sys.argv[1:3])
    cases=tuple(map(int,sys.argv[3:])) or ALL
    p=Planet()
    print(json.dumps([readout(p,q,out,s) for s in cases],indent=1,allow_nan=False))
