"""Fresh rock, thermal and drainage owners on a single authenticated calendar."""
from pathlib import Path
import numpy as np
from hashlib import sha256
import sys
import json
from ground import E,read_solid,subset
from physical_access import states,bind,read_access,Planet,fingerprint,content,read
from supply5 import hydrology
from terrain4 import ribbon,make,water
from tiles import surface,N
from bands4 import inputs
from local5 import FIELDS,shared,local,verify
from water_support import material
from open_water import physical
from simulation import save,emit

VERSION='lab-spherical-environment-1'


def put(path,data):
    b=json.dumps(data,allow_nan=False,separators=(',',':')).encode()
    path.write_bytes(b)
    return sha256(b).hexdigest()


def origin(out,p,row,m,x,proof=None):
    s=m['seed']
    solid,_=read_solid(out,s)
    kin=read(out/f'{s}-kinship.json')
    if proof is None:
        proof=next(q for q in read(E/'ground.json') if q['seed']==s)
    if proof['seed']!=s:
        raise ValueError('mixed material source')
    packet=subset(p,solid,x,kin)
    blob=(out/f'{s}-ground.json').read_bytes()
    if not (sha256(blob).hexdigest()==proof['sha'] and json.loads(blob)==packet and
            fingerprint(solid)==row['surface']==proof['origin'] and
            fingerprint(kin)==proof['kinship'] and kin['seed']==s):
        raise ValueError('incompatible ground')
    return kin,solid,packet,proof


def at_sites(p,t,x,o):
    climate=inputs(p,x,o)
    rock,mask,bands,measurements,summary=ribbon(p,t,x,o,climate)
    v=local(p,FIELDS,t,climate,o)
    counts,error=verify(mask,v)
    arrays=dict(value=v,band=mask,**counts)
    for k in ('precip','rain','melt'):
        common,pulse=shared(o[k])
        arrays[k+'CommonKgM2']=common
        arrays[k+'PulseKgM2']=pulse
    regions=[dict(id='band_'+str(anchor),count=int(n),mean=x.tolist()) for anchor,n,x in zip(
                   counts['anchors'],counts['areaCells'],counts['mean'],strict=True)]
    assert sum(r['count'] for r in regions)==N and len(regions)==len(bands)
    return arrays,regions,error,rock,bands


def rebuild(p,out,row,a,*,ground_proof=None):
    m,x,o,_,ledger,_,clock=bind(p,out,row)
    n=m['steps']
    s=m['seed']
    kin,solid,packet,g=origin(out,p,row,m,x,ground_proof)
    access=read_access(out,row,a)
    t=surface(p,x,o)
    arrays,regions,error,rock,bands=at_sites(p,t,x,o)
    mask=arrays['band']
    for k,v in dict(rock=rock,body=t.body,sea=t.sea).items():
        assert np.array_equal(v,packet['mesh'][k])
    rec,mountains,axes=make(p,x,t,kin,rock,mask,solid)
    assert all(v==rec[k] for k,v in packet['layers'].items() if k!='macroSeed')
    assert axes==packet['axes']
    familiar=dict(duty=access['effectiveFraction'],allDays=np.where(
        (access['network']==n).all(0),access['networkKm'].mean(0),np.inf))
    ids,rows,priors=water(p,t,x,o,m,rock,mask,mountains,familiar)
    evidence=hydrology(m,x,o,access,ids,priors)
    seas,seaRows,checks=physical(p,x,ledger['tick'],t.sea,n,t)
    byKey={r['seaRegionId']:r for r in seaRows}
    assert len(byKey)==len(seaRows)==len(rec['seaRegions'])
    for item in rec['seaRegions']:
        q=byKey[item['seaRegionId']]
        assert item['stormPressure'] is None and item['navigability'] is None
        item['navigability']=q['navigability']
    rec.update(macroSeed=m['streams']['macroGeographySeed'],version=VERSION,
        worldBounds=dict(width=256,height=128),climateBands=bands,riverBasins=rows)
    table=dict(climate=mask,rock=rock,drainage=ids,sea=t.sea,body=t.body)
    d=out/m['mode']/'bound'
    save(str(d/f'{s}-grid.npz'),**table)
    save(str(d/f'{s}-local.npz'),**arrays)
    save(str(d/f'{s}-seas.npz'),**seas)
    cert=dict(origin=row['origin'],access=fingerprint(a),seed=s,ground=g['sha'],kinship=g['kinship'],
         stone=g['origin'],ledger=fingerprint(clock),source=m['version'],mode=m['mode'],steps=n,
         seas=content(seas),W=fingerprint(m['W']),streams=fingerprint(m['streams']))
    src=dict(version=VERSION,seed=s,physical=fingerprint(m),certificate=cert,
        fields=FIELDS,coordinates=content(table),local=content(arrays),coverage=N,
        axes=axes,streams=m['streams'],regions=regions,water=evidence,groups=rec,seas=seaRows)
    support,stats=material(p,m,x,o,ledger['tick'],src,table,cert,access)
    base=put(d/f'{s}-environment.json',src)
    fresh=put(d/f'{s}-water.json',support)
    print(s,m['mode'],len(rows),len(bands),len(seaRows),file=sys.stderr,flush=True)
    return dict(seed=s,origin=fingerprint(m),version=VERSION,certificate=cert,input=base,support=fresh,
              coordinates=src['coordinates'],local=src['local'],integralError=error,
              climate=len(bands),seas=len(seaRows),checks=checks,**stats)


if __name__=='__main__':
    out=Path(sys.argv[1])
    p=Planet()
    cases=states()
    seals=read(E/'access-2.json')['observed']
    print(json.dumps([rebuild(p,out,row,a) for row,a in zip(cases,seals,strict=True)],indent=1,allow_nan=False))
