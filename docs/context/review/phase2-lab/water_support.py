"""Water-fields-1: physical observations by actual address and season. No gameplay units."""
from pathlib import Path
from hashlib import sha256
import json
from functools import cache
import sys
import numpy as np
from roots import ALL,snapshot,fingerprint,read,HOME
from sphere import Planet,N
from proof4 import unpack
from ledger5 import content

VERSION='water-fields-1'


@cache
def archived_phase2():
    return {r['seed']:r['phase2'] for r in read(HOME/'evidence'/'ten.json')}


def contact(p,land,clock,n,access):
    # Count the union at the same tick, not the sum of durations or a union of seasons.
    sites=np.flatnonzero(land)
    counts=np.zeros((4,N),dtype=np.int32)
    for k in range(4):
        row=clock[k*n:(k+1)*n]
        def bit(j):
            return np.unpackbits(row[:,j],axis=1,bitorder='little').astype(bool)
        dry=~bit(1)[:,sites]
        lake=bit(3)
        bank=dry&(lake[:,p.neighbors[sites,0]]|lake[:,p.neighbors[sites,1]]|
                  lake[:,p.neighbors[sites,2]]|lake[:,p.neighbors[sites,3]])
        stream=dry&bit(4)[:,sites]
        renewal=dry&bit(5)[:,sites]
        assert not np.any(renewal&~stream)
        for tag,array in [('newLocal',renewal),('movement',stream),('dry',dry),('direct',bank),
                          ('local',bank|stream)]:
            if not np.array_equal(array.sum(0),access[tag][k,sites]):
                raise ValueError('incompatible '+tag)
        counts[k,sites]=(bank|renewal).sum(0)
    return counts


def read_geometry(q,s):
    from roots import CONFIRMED
    folder=q/'projection'/'cosine-1'
    source=(folder/f'{s}-input.json').read_bytes()
    pp=archived_phase2()[s]
    if sha256(source).hexdigest()!=pp['input']:
        raise ValueError('stale projection')
    data=json.loads(source)
    coord=unpack(folder/f'{s}-addresses.npz')
    if not (data['certificate']==CONFIRMED[s] and data['coordinates']==pp['coordinates']==content(coord)):
        raise ValueError('misaligned coordinates')
    return data,coord


def grouping(ids,prefix):
    named,inv,sizes=np.unique(ids,return_counts=True,return_inverse=True)
    return [prefix+str(k) for k in named],inv.ravel(),sizes


def support(p,q,out,s):
    from roots import CONFIRMED
    m,x,obs,w,clock=snapshot(p,q,s,tick=True)
    data,coord=read_geometry(q,s)
    land=x['z']>0
    n=m['steps']
    assert np.array_equal(land,coord['drainage']>=0) and np.array_equal(land,coord['body']>=0)
    assert np.array_equal(land,coord['sea']<0) and np.all(coord['rock']>=0) and np.all(coord['climate']>=0)
    folder=q/'access'/'cosine-1'
    access=unpack(folder/f'{s}.npz')
    receipt=read(folder/f'{s}.json')
    cert=CONFIRMED[s]
    assert fingerprint(receipt)==cert['access'] and receipt['fields']==content(access)
    assert m['streams']==data['streams'] and cert['origin']==data['physical']
    output,summary=material(p,m,x,obs,clock,data,coord,cert,access)
    raw=json.dumps(output,separators=(',',':'),allow_nan=False).encode()
    (out/f'{s}-water.json').write_bytes(raw)
    result=dict(seed=s,origin=cert['origin'],input=archived_phase2()[s]['input'],support=sha256(raw).hexdigest(),**summary)
    print(s,result['regions'],result['noDry'],result['overlap'],file=sys.stderr,flush=True)
    return result


def material(p,m,x,obs,clock,data,coord,cert,access):
    """Pure carrier. Both callers authenticate their own versioned physical sources."""
    s=m['seed']
    land=x['z']>0
    n=m['steps']
    assert np.array_equal(land,coord['drainage']>=0) and np.array_equal(land,coord['body']>=0)
    assert np.array_equal(land,coord['sea']<0) and np.all(coord['rock']>=0) and np.all(coord['climate']>=0)
    assert cert['origin']==data['physical'] and data['coordinates']==content(coord)
    assert m['streams']==data['streams'] and cert['seed']==s
    wet=contact(p,land,clock,n,access)
    ids,inv,size=grouping(coord['drainage'][land],'drain_')
    if set(ids)!={r['riverBasinId'] for r in data['groups']['riverBasins']} or len(ids)!=len(data['water']):
        raise ValueError('invalid watershed assignment')
    def aggregate(a):
        if a.shape!=(4,N):
            raise ValueError('missing quarters')
        return np.stack([np.bincount(inv,t[land],minlength=len(ids))for t in a],axis=1)
    def ratio(eligible,gap,total):
        if not (np.all(total>=0) and (total[eligible]>0).all() and
                np.all((gap>=0)&(gap<=total+1.e-10))):
            raise ValueError('invalid physical shortage')
        # Sum only *measured* exposures. Store their sample sizes as well.
        return np.divide(gap,total,out=np.zeros_like(total),where=eligible)
    D,E,rain,thaw=[obs[k][8:] for k in ('airDeficit','evap','rain','melt')]
    if (D<E).any() or np.any((rain<0)|(thaw<0)|(E<0)):
        raise ValueError('inconsistent liquid exchange')
    active=D>0
    exposed=active&~obs['inundated'][8:].astype(bool)
    deficit=ratio(active,D-E,D)
    lack=ratio(exposed,np.maximum(0.,D-(rain+thaw)),D)
    stages=dict(dry=access['dry'],anyLocal=access['local'],locallyBacked=wet,bank=access['direct'],
                renewed=access['newLocal'],paths=access['network'],newPaths=access['newPath'],
                flowing=access['movement'],opportunity=D,exchanged=E,positive=active,
                unmet=deficit,exposed=exposed,drought=lack,rain=rain,thaw=thaw,
                snowEnd=obs['snow'][8:])
    # These are sums of kg/m2 over an equal-area mesh. Multiply by cell area exactly once.
    ends=(x['down']>=0)&(x['z'][x['down']]<=0)
    stages.update(exit=np.where(ends,obs['terminal'][8:],0.),
                  exitWarm=np.where(ends,access['warmDryKgM2'],0.),
                  exitRenewed=np.where(ends,access['supportedKgM2'],0.))
    values={k:aggregate(v) for k,v in stages.items()}
    f=1-access['dry'].sum(0)/(4*n)
    flood=np.bincount(inv,(4*f*(1-f))[land])/size
    locations={r['id']:r for r in data['water']}
    samples=[]
    for j,key in enumerate(ids):
        row=locations[key]
        assert np.isclose(row['lakeVariation'],flood[j],atol=1.e-13)
        assert row['cells']==size[j] and row['steps']==4*n
        obj={k:v[j].tolist() for k,v in values.items()}
        for k,r in [('opportunity','opportunityKg'),('exchanged','exchangedKg'),('exit','outletKg'),
                    ('exitWarm','outletWarmKg'),('exitRenewed','renewalWarmKg')]:
            assert np.isclose(sum(obj[k])*p.area,row[r],rtol=2.e-12,atol=1.e-90)
        samples.append(dict(id=key,cells=int(size[j]),variation=float(flood[j]),**obj))
    # Independent reference per actual land address; no inheritance via all relief neighbours.
    pairs={k:coord[k].tolist() for k in ('rock','climate','drainage','body','sea')}
    output=dict(version=VERSION,seed=s,physical=cert['origin'],coordinates=data['coordinates'],
                activity=cert['access'],steps=n,dt=m['forcing']['seconds'],areaM2=p.area,mesh=pairs,rows=samples)
    result=dict(
                regions=len(ids),land=int(len(inv)),n=n,areaM2=p.area,positive=int(active[:,land].sum()),
                exposed=int(exposed[:,land].sum()),noDry=int(np.sum(values['dry'].sum(1)==0)),
                noDemand=int(np.sum(values['positive'].sum(1)==0)),noDroughtExposure=int(np.sum(values['exposed'].sum(1)==0)),
                overlap=int((access['direct']+access['newLocal']-wet).sum()),
                onlyInitialOrUnknown=int((access['local']-wet).sum()))
    assert result['overlap']>=0 and result['onlyInitialOrUnknown']>=0
    return output,result


if __name__=='__main__':
    q,out=map(Path,sys.argv[1:3])
    cases=tuple(map(int,sys.argv[3:])) or ALL
    p=Planet()
    print(json.dumps([support(p,q,out,s) for s in cases],indent=1,allow_nan=False))
