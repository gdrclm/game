"""Generate and validate typed laboratory projections. No serializer of approved Phase 2 packages."""
import json
import sys
import subprocess
from collections import Counter
from pathlib import Path
from hashlib import sha256
import numpy as np
from settings import HERE,VERSION,ROOTS,HOLDOUT
from proof4 import read, Planet, load, fingerprint, reject
from simulation import save,emit
from bands4 import REV,inputs as climate_inputs,annual
from terrain4 import ribbon,make,water
from tiles import surface,N,digest
import fresh4


def controls(p):
    z=np.zeros((12,N))
    z[::4]=4.
    z[:4]=1.
    z[:,1]=0.
    repeat,focus=annual(z)
    assert np.isnan(repeat[:,1]).all() and np.isnan(focus[:,1]).all()
    assert np.array_equal(repeat[:,2],[.25,1.]) and np.array_equal(focus[:,2],[0.,1.,1.])
    reject(annual,z[:-1])
    z[0,0]=np.nan
    reject(annual,z)
    return dict(years=True,annualMissing=True,negative=2,water=fresh4.controls(p))


def joined(base,t,m,kin):
    # Partial survey observations remain separate from any strategic interpretation.
    s=m['seed']
    survey=read(base/f'{s}-cuts.json')
    proof=read(base/f'{s}-route-proof.json')
    data=read(base/f'{s}-linked.json')
    if not (proof['identity']==survey['identity']==fingerprint(m) and
            fingerprint(kin)==survey['certificate'] and fingerprint(survey)==proof['cuts'] and
            fingerprint(data)==proof['linked']['evidence']):
        raise ValueError('network from another surface')
    owner=data['owner']
    sites=data['input']['ports']
    assert all(t.portToken[r['port']].tolist()==r['cell'] for r in sites)
    assert all(t.oceanId[r['port']]==t.ocean for r in sites)
    actual={x['id']:x for x in data['report']}
    assert all(q[1] in actual for q in owner['links'])
    assert all(r['adjacentRegions']==['sea_'+str(t.ocean)] for r in owner['chokepoints'])
    return owner['chokepoints'],dict(coast=len(t.water),ports=len(sites),
        fronts=survey['coverage']['water']['directFrontiers'],surveyed=len(owner['candidateRoutes']),
        provisionalChokes=len(owner['chokepoints']),physicalEvidence=proof['linked']['evidence'],
        eligibleGroups=sum(v['supported'] for v in survey['linksToAncestry']),
        operationalCost=owner['operationalCost'])


def packet(p,y,seed):
    base=y/'joint'
    d=y/'assay'
    d.mkdir(exist_ok=True,parents=True)
    name=d/str(seed)
    cert=read(base/f'{seed}-proof.json')
    m,x,o=load(p,y,seed,pinned=cert['identity'])
    t=surface(p,x,o)
    kin=read(base/f'{seed}-identity.json')
    assert kin['z']==m['support'] and kin['source']==m['geology']['source']
    access,fresh=fresh4.measure(p,x,o,m)
    w=climate_inputs(p,x,o)
    r,c,bands,e,details=ribbon(p,t,x,o,w)
    rec,links,axes=make(p,x,t,kin,r,c,m)
    ids,a,priors=water(p,t,x,o,m,r,c,links,access)
    chokepoints,reach=joined(base,t,m,kin)
    # No declaration that the conditional typed records suffice for strict gameplay.
    rec.update(macroSeed=m['streams']['macroGeographySeed'],version=VERSION,
        worldBounds=dict(width=256,height=128),climateBands=bands,riverBasins=a,
        chokepoints=chokepoints,archipelagoRegions=[],strategicRegions=[],macroRoutes=[],
        isolatedZones=[],coastalOpportunityMap=[])
    payload=dict(seed=seed,identity=cert['identity'],version=VERSION,revision=REV,streams=m['streams'],
                 classification=details['classification'],axes=axes,groups=rec,bands=e,water=priors)
    emit(str(name)+'-input.json',payload)
    save(str(name)+'-addresses.npz',climate=c,relief=r,drainage=ids,sea=t.sea,body=t.body,
         **access,**{k:v for k,v in w.items() if isinstance(v,np.ndarray)})
    result=dict(seed=seed,provenance=sha256(Path(str(name)+'-input.json').read_bytes()).hexdigest(),
                signature=cert['identity'],feet=digest(c,r,ids,t.sea,t.body),
                sources=details,access=fresh,network=reach,
                drainageChart=dict(Counter(v['method'] for v in priors)))
    emit(str(name)+'-measurements.json',result)
    return result


def probe(y,seed):
    name=y/'assay'/str(seed)
    result=read(Path(str(name)+'-measurements.json'))
    encoded=Path(str(name)+'-input.json').read_bytes()
    sig=sha256(encoded).hexdigest()
    if sig!=result['provenance'] or fingerprint(read(y/'joint'/f'{seed}.json'))!=result['signature']:
        raise ValueError('unbound observations or stale source')
    data=json.loads(subprocess.check_output(['node',HERE/'owners4.cjs',sig],input=encoded))
    assessment=data.pop('summary')
    assert (assessment['identity']==result['signature'] and assessment['seed']==seed and
            assessment['source']==sig and assessment['version']==VERSION)
    result.update(interpreted=assessment,typed=fingerprint(data['groups']),
                  response=fingerprint(data['profiles']))
    emit(str(name)+'-projected.json',data)
    emit(str(name)+'-report.json',result)
    print(seed,assessment['linked'],assessment['sky']['changes'],assessment['strict']['first'],flush=True)
    return result


if __name__=='__main__':
    y=Path(sys.argv[1])
    phase=sys.argv[2]
    assert phase in ('measure','probe','combined')
    p=Planet()
    print(controls(p),flush=True)
    for s in map(int,sys.argv[3:]):
        if phase!='probe':
            packet(p,y,s)
        if phase!='measure':
            probe(y,s)
