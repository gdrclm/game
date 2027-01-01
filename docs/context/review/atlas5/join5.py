"""One certificate per world, no admission feedback or omission of unsupported outcomes."""
from pathlib import Path
from functools import cache
import sys
import json
from hashlib import sha256
import numpy as np
from lab5 import VERSION,HOME,PRIOR,BLIND
from proof4 import fingerprint,read
from verify_supply5 import compare

ALL=PRIOR+BLIND
EVIDENCE=HOME/'evidence'/'inputs'


# Historic controls are opened only by their explicit readers.
@cache
def _archive(name):
    if name == 'REPEATS':
        return {r['seed']:r for r in read(EVIDENCE/'replay-controls.json')}
    raise AttributeError(name)


__getattr__ = _archive


def subset(source,names):
    return {k:source[k] for k in names.split()}


def load(q,y,s):
    REPEATS = _archive('REPEATS')
    if s in REPEATS:
        proof=REPEATS[s]
        assert proof['replay'] is True
    else:
        proof=read(EVIDENCE/f'{s}.json')[0]
        assert read(q/'cert'/f'{s}.json')==[proof]
    stage=q/proof['mode']
    m=read(stage/f'{s}.json')
    name=m['mode']
    origin=proof['id']
    assert name=='cosine-1' and m['version']==VERSION and proof['seed']==s==m['seed']
    assert origin==fingerprint(m) and len(m['streams'])==14
    assert proof['worst']<=1.e-9 and proof['channel']<=1e-8 and proof['maxCFL']<=1 and proof['negative']==14
    if s in PRIOR:
        old=read(y/'joint'/f'{s}.json')
        assert proof['previous']==fingerprint(old) and m['support']==old['support']
        assert old['W']==m['W'] and old['streams']==m['streams']
        past=old['years'][-1]
    else:
        assert 'previous' not in proof
        past=None
    def at(area,tail=''):
        return read(q/area/name/f'{s}{tail}.json')
    w,a,n,h,local=(at('witness'),at('access'),at('network','-summary'),at('sailing'),at('local'))
    inventory=at('network','-cuts')
    bodies=at('network','-identity')
    root=read(q/'cross'/f'{s}.json')[0]
    assert root['origin']==origin==a['source']==w['physical']==h['physical']==local['physical']==n['physical']
    for k,rec in [('alternative',w),('access',a),('survey',n),('times',h)]:
        assert root[k]==fingerprint(rec)
    assert root['ledger']==a['clock']==h['clock']
    assert n['inventory']==fingerprint(inventory) and inventory['certificate']==fingerprint(bodies)
    assert m['support']==bodies['z']
    assert a['n']==m['steps']==h['n'] and a['checks']['reference']==24
    assert h['operatingCost'] is h['stormRate'] is a['deliveryOrPotability'] is None
    own=compare(q,s)
    assert own['local']==local['data'] and own['land']==a['totalLand']
    assert own['physical']==origin and own['intake']['missing_required_root_support']==1
    phys=subset(proof,'maxCFL channel worst negative replay dry events snow')
    imm=subset(m,'W support regional profile')
    phys.update(imm,streams=fingerprint(m['streams']),year=m['years'][-1],prior=past,n=m['steps'])
    ident={k:len(bodies[k]) for k in ('continents','mountains','A','B','islands','largeWithoutSaddle')}
    ident.update(subset(n,'marine shores lateWet allSeas atlas'))
    ident.update(rejected=bodies['rejected'],equivalence=None)
    water=subset(a,'totalLand annualExitKg renewalAtExitsKg streamWindowOnly accessWindowOnly accessSameStepOnly '
        'motionWithoutProof movingTicksWithoutProof testedPositiveWithoutProof checks')
    assert water['renewalAtExitsKg']<=water['annualExitKg']
    water['counts']={k:subset(v,'any perennial everySeason ticks') for k,v in a['counts'].items()}
    assert sum(v['ticks'] for v in [water['counts']['local'],water['counts']['near']])==water['counts']['network']['ticks']
    signal=subset(local,'labels noCommonRainfall traces integralMax localMean')
    links={}
    for k in ('linked','expanded'):
        survey,obs,add=n[k],h[k],w[k]
        threshold=survey['score']
        assert threshold['strict'] is None and threshold['minimum']==.30
        assert threshold['rawScore']==root['scope'][k]['conditionalScore']
        assert obs['rootPairs']==root['scope'][k]['routes']
        assert obs['denominator']==4*m['steps']*obs['rootPairs']
        assert obs['selectedOpenSteps']+obs['sampledAlternative']==obs['possibleBySampledLink']
        assert obs['possibleBySampledLink']+add['covered']==obs['possibleSteps']
        assert obs['possibleSteps']+obs['noPhysicalLink']==obs['denominator']
        assert not add['remaining'] and add['covered']==add['rerouted']+add['otherCoasts']
        assert add['covered']==obs['missedBySurvey']==root['scope'][k]['recovered']
        assert add['trajectories']==root['scope'][k]['additional']
        links[k]=dict(score=threshold['rawScore'],criteria=threshold['componentScores'],
            passes=threshold['passes'],price=h['operatingCost'],storm=h['stormRate'],
            **subset(obs,'ports movements lines rootPairs denominator selectedOpenSteps fullYear everOpen '
                'endsButNoLane seaButNoApproach sampledAlternative requiresTransit possibleSteps noPhysicalLink '
                'rainStepExposure maxSideWind'),
            **subset(add,'trajectories covered rerouted otherCoasts remaining bodiesWithTransit'))
    return dict(seed=s,sample='primary' if s in PRIOR[:4] else 'previous' if s in PRIOR else 'blind',
                certificate=root,physical=phys,geometry=ident,water=water,climate=signal,network=links,phase2=own)


if __name__=='__main__':
    q,y=map(Path,sys.argv[1:3])
    roots=tuple(map(int,sys.argv[3:])) or ALL
    assert set(roots)<=set(ALL) and len(set(roots))==len(roots)
    rows=[]
    for seed in roots:
        rows.append(load(q,y,seed))
    print(json.dumps(rows,allow_nan=False,indent=1))
