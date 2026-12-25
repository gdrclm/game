"""Build the physical ground subset without any climate, routes or synthetic regions."""
from pathlib import Path
import numpy as np
from types import SimpleNamespace
import sys
import json
from hashlib import sha256
from solid_source import generate,VERSION,prepare,tests,ALL,E
from roots import snapshot,read
from geophysical import derive,inputs,Planet,N
from tiles import components,LIMIT
from kinship import support,mountain_systems
from terrain4 import structural,split,make
from simulation import save,emit,refine,season_signature
from proof4 import fingerprint,unpack
from pin import digest

HOLD=tuple(int.from_bytes(sha256(f'paths:phase2:spherical-source-2:holdout:{j}'.encode()).digest()[:4],'big')
           for j in range(4))


def geography(p,x):
    above=x['z']>0
    body=components(above,p.i,p.j)
    sea=components(~above,p.i,p.j)
    sizes=np.bincount(body[above],minlength=N)
    water=np.bincount(sea[~above],minlength=N)
    return SimpleNamespace(body=body,sea=sea,sizes=sizes,seas=water,ocean=int(water.argmax()))


def subset(p,m,x,kin):
    # All root records keep the parent coordinate. No false climate IDs are fabricated.
    t=geography(p,x)
    rock=split(p,(x['owners'],x['z']>0))
    assert m['geology']['version']==m['version']==VERSION
    assert kin['seed']==m['seed'] and kin['source']==m['geology']['source'] and kin['z']==digest(x['z'])
    assert kin['mountains']==mountain_systems(p,x,x['gap'])
    assert sorted(k['anchorCell'] for k in kin['continents'])==np.flatnonzero(t.sizes>=LIMIT).tolist()
    assert sorted(k['anchor'] for k in kin['islands'])==np.flatnonzero((t.sizes>0)&(t.sizes<LIMIT)).tolist()
    plates,relief,mountains,feeds,link,axes=structural(p,x,t,kin,rock,m)
    obs=derive(p,x,m,dict(rock=rock),inputs(m['seed'])['motion'])
    origin=fingerprint(m)
    coordinates=digest(rock,t.body,t.sea)
    obs.update(origin=origin,areaKeys=coordinates,paired=True)
    data=dict(plates=plates,volcanicZones=feeds,mountainSystems=mountains,reliefRegions=relief,macroSeed=obs['macro'])
    for k in kin['mountains']:
        assert all(link[u]==k['id'] for u in k['cells'])
    return dict(observed=obs,kinship=fingerprint(kin),layers=data,axes=axes,
                mesh=dict(rock=rock.tolist(),body=t.body.tolist(),sea=t.sea.tolist()))


def read_solid(out,s):
    tag=out/'stone'/str(s)
    m=read(tag.with_suffix('.json'))
    x=unpack(tag.with_suffix('.npz'))
    if (m['version']!=VERSION or m['seed']!=s or season_signature(x)!=m['physical']
         or m['fine']!=digest(x['fineIds'],x['fineZ'])
         or m['geology']['classTransfer']!=digest(x['q'],x['oceanShare'])):
        raise ValueError('incompatible physical source')
    return m,x


def historical(p,q,s):
    # Verify the interface split without generating any archived world.
    d=q/'projection'/'cosine-1'
    raw=read(d/f'{s}-input.json')
    m,x,obs,w=snapshot(p,q,s)
    kin=read(q/'network'/'cosine-1'/f'{s}-identity.json')
    assert kin['z']==m['support'] and kin['seed']==s
    c=unpack(d/f'{s}-addresses.npz')
    t=geography(p,x)
    assert np.array_equal(t.sea,c['sea']) and np.array_equal(t.body,c['body'])
    groups,_,axes=make(p,x,t,kin,c['rock'],c['climate'],m)
    assert raw['axes']==axes and all(v==raw['groups'][k] for k,v in groups.items())
    return kin


def evaluate(p,d,q,out,s,native):
    # Evaluation harness only. The physical build takes one explicit seed.
    historicalLink=None
    if not native:
        proof=next(t for t in read(E/'solid.json') if t['seed']==s)
        m,x=read_solid(out,s)
        assert fingerprint(m)==proof['seal']
        old=historical(p,q,s)
    else:
        m,x=prepare(p,d,s)
        tag=out/'stone'/str(s)
        save(tag.with_suffix('.npz'),**x)
        emit(tag.with_suffix('.json'),m)
        assert read_solid(out,s)[0]==m
    root=generate(p,d,s)
    assert root.proof==m['geology'] and root.centres==m['centres']
    assert all(np.array_equal(x[k],v) for k,v in root.fields.items())
    kin=support(p,root)
    packet=subset(p,m,x,kin)
    if not native:
        def identity(v):
            return dict(ranges=sorted(t['id'] for t in v['mountains']),
                origins=sorted(t['anchor'] for t in v['islands']),
                support=[(t['anchorCell'],t['supported']) for t in v['continents']])
        historicalLink=dict(identicalStructure=identity(old)==identity(kin),
            sameA=old['A']==kin['A'],sameB=old['B']==kin['B'],sameSource=old['source']==kin['source'])
    tag=out/str(s)
    raw=json.dumps(packet,allow_nan=False,separators=(',',':')).encode()
    (out/f'{s}-ground.json').write_bytes(raw)
    emit(str(tag)+'-kinship.json',kin)
    print(s,len(kin['continents']),len(kin['islands']),len(kin['mountains']),len(m['centres']),historicalLink,
          file=sys.stderr,flush=True)
    return dict(seed=s,origin=fingerprint(m),physical=m['physical'],kinship=packet['kinship'],
           source=packet['observed']['areaKeys'],sha=sha256(raw).hexdigest(),
           measured=dict(continents=len(kin['continents']),supported=sum(int(u['supported']) for u in kin['continents']),
                  islands=len(kin['islands']),mountains=len(kin['mountains']),zones=len(m['centres']),
                  A=len(kin['A']),B=len(kin['B']),sites=m['geology']['mantle']['active']),
           legacyInterface=historicalLink)


if __name__=='__main__':
    tests()
    p=Planet()
    d,q,out=map(Path,sys.argv[1:4])
    (out/'stone').mkdir(exist_ok=True,parents=True)
    independent=sys.argv[4:]==['--reserved-pair']
    cases=HOLD[:2] if independent else (tuple(map(int,sys.argv[4:])) or ALL)
    print(json.dumps([evaluate(p,d,q,out,s,independent) for s in cases],indent=1,allow_nan=False))
