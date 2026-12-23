"""Read back every generated manifest and physical address. This is not a game export."""
from pathlib import Path
from hashlib import sha256
import sys
import json
import numpy as np
from settings import HERE,ROOTS,HOLDOUT
from proof4 import read,unpack,fingerprint,PARTS,load,Planet
from pin import digest
from fresh4 import controls
from terrain4 import partition,extent
from curved4 import lambert

E=HERE/'evidence'


def verify(p,y,s):
    evidence=E if s in ROOTS else E/'holdout'
    folder=y/'joint'
    for k in ('','-proof','-identity','-cuts','-route-proof'):
        name=f'{s}{k}.json'
        assert read(folder/name)==read(evidence/name),name
    for ext in PARTS:
        assert (folder/f'{s}{ext}').read_bytes()==(y/'repeat'/f'{s}{ext}').read_bytes(),(s,ext)
    proof=read(evidence/f'{s}-proof.json')
    assert proof['replay']
    m,x,o=load(p,y,s,pinned=proof['identity'])
    kin=read(evidence/f'{s}-identity.json')
    assert kin['z']==m['support'] and kin['source']==m['geology']['source']
    survey=read(evidence/f'{s}-cuts.json')
    path=read(evidence/f'{s}-route-proof.json')
    assert fingerprint(kin)==survey['certificate'] and fingerprint(survey)==path['cuts']
    if s in HOLDOUT:
        audit=read(evidence/f'{s}-survey.json')
        transport=read(evidence/f'{s}-transport.json')
        assert audit['transport']==fingerprint(transport) and audit['source']==fingerprint(kin)
    else:
        transport=next(q for q in read(E/'routes-verified.json') if q['seed']==s)
    assert transport['routeHash']==fingerprint(path) and survey['identity']==proof['identity']
    for sample in ['linked','expanded']:
        wire=read(folder/f'{s}-{sample}.json')
        assert path[sample]['evidence']==fingerprint(wire)
    records=y/'assay'
    report=read(records/f'{s}-report.json')
    assert report==read(E/'owners'/f'{s}-report.json')
    raw=(records/f'{s}-input.json').read_bytes()
    assert report['provenance']==report['interpreted']['source']==sha256(raw).hexdigest()
    a=unpack(records/f'{s}-addresses.npz')
    assert digest(*[a[v] for v in ['climate','relief','drainage','sea','body']])==report['feet']
    assert digest(a['seasonal'],a['allDays'],a['duty'])==report['access']['spatial']
    assert digest(a['humidity'],a['temperature'],a['seasonality'],a['deficit'])==report['sources']['spatial']
    assert digest(a['repeat'],a['concentration'],a['quarterly'])==report['sources']['temporal']
    query=json.loads(raw)
    assert query['identity']==report['signature']==fingerprint(m) and query['streams']==m['streams']
    area={r['id']:r for r in query['water']}
    seams={}
    for key,ids in partition(a['drainage']).items():
        r=area['drain_'+str(key)]
        if extent(p,ids)[0] is None:
            value=lambert(p,ids)
            assert r['method']=='spherical_rim' and r['geometry']==value
            seams[str(key)]=value
    result=read(records/f'{s}-projected.json')
    assert report['typed']==fingerprint(result['groups'])
    assert report['response']==fingerprint(result['profiles'])
    generated=report['interpreted']
    assert not generated['strict']['valid'] and not generated['strict']['intake']
    assert generated['strict']['first']['message'].startswith('[worldgen/phase2] Invalid MacroGeographyPackage intake')
    assert generated['storm']['score'] is None
    assert not any(generated['records'][key]['rejected'] for key in
            ['continents','mountainSystems','climateBands','reliefRegions','riverBasins'])
    summary=next(q for q in read(E/'owners/contracts-final.json')['roots'] if q['seed']==s)
    projection=next(q for q in read(evidence/('handoff.json' if s in ROOTS else 'handoff_holdout.json'))['worlds']
                     if q['seed']==s)
    region=next(q for q in read(evidence/('regional-all.json' if s in ROOTS else 'regional_holdout.json'))
                if q['seed']==s)
    coverage=next(q for q in read(E/'extent.json')['worlds'] if q['seed']==s)
    assert projection['hash']==coverage['identity']==summary['identity']==fingerprint(m)==region['origin']
    assert summary['publicReplay'] and len(summary['records'])==11 and summary['links']['brokenAfter']==2
    assert summary['links']['brokenBefore']==0 and summary['links']['restored']
    assert coverage['islands']['total']==len(kin['islands'])==region['physical']==region['retained']
    assert projection['size']==survey['coverage']['totalNodes']
    assert path['linked']['score']['minimum']==.30 and coverage['v2Admission'] is None
    return dict(seed=s,identity=fingerprint(m),reference=fingerprint(report),curvature=seams,
                access=projection['size'],signals=len(result['profiles']['climate']),
                discharge=len(result['profiles']['water']),lines=sum(transport[k]['lines'] for k in ('linked','expanded')),
                strict=generated['strict']['intake'])


if __name__=='__main__':
    y=Path(sys.argv[1])
    p=Planet()
    assert tuple(int.from_bytes(sha256(f'paths:atlas4:blind:{i}'.encode()).digest()[:4],'big')
                 for i in range(4))==HOLDOUT
    controls(p)
    rows=[verify(p,y,s) for s in ROOTS+HOLDOUT]
    print(json.dumps(rows,allow_nan=False,indent=1))
