"""Cross-check published evidence and reject omissions even when a summary remains internally valid."""
from pathlib import Path
import sys
import json
from hashlib import sha256
from lab5 import HOME,PRIOR,BLIND
from join5 import ALL
from proof4 import read,fingerprint

E=HOME/'evidence'


def table(data,key):
    assert [row['seed'] for row in data]==list(ALL),key
    return {r['seed']:r for r in data}


def verify(rows,traces,views,tests):
    worlds=table(rows,'worlds')
    trace=table(traces,'footprints')
    wire=table(views,'2D')
    rerun={r['seed']:r for r in tests['real']}
    assert len(tests['real'])==len(ALL) and set(rerun)==set(ALL)
    answer=[]
    for s,r in worlds.items():
        w,t,v,controls=wire[s],trace[s],r['phase2'],rerun[s]
        h=w['handoff']
        physical=r['physical']
        assert r['certificate']['origin']==v['physical']==w['origin']==h['identity']==t['sources']['cosine']
        assert r['certificate']['ledger']==w['binding'] and w['local']==v['local']
        assert w['geometry']['coastline']==r['geometry']['shores']
        assert w['geometry']['nonCartesianMacroFaces']==382 and w['regionalError']<1e-13
        assert h['seed']==s and h['allObservations']==46*32768*12 and not h['integrated']
        assert h['allPositions']>32768 and len(set(k['source'] for k in h['views']))==1
        assert h['negativeControls']==9 and len(set(k['zoom'] for k in h['views']))==3
        assert controls['hash']==v['input'] and controls['reversed']==v['records'] and controls['refs']==v['references']
        assert v['intake']['missing_required_root_support']==1 and v['intake']['insufficient_required_root_records']>0
        assert (s in BLIND)==(physical['prior'] is None) and not r['geometry']['equivalence']
        assert t['summary']['cosine']['0']['below']==physical['year']['almostDry']
        assert t['summary']['cosine']['land']['count']==v['land']
        if s in PRIOR:
            assert t['summary']['step']['0']['below']==physical['prior']['almostDry']
        for k,sub in r['network'].items():
            assert sub['score']==r['certificate']['scope'][k]['conditionalScore'] and sub['remaining']==0
            assert sub['price'] is sub['storm'] is None
            assert sum(sub[j] for j in ('selectedOpenSteps','sampledAlternative','rerouted','otherCoasts',
                       'noPhysicalLink'))==sub['denominator']
        answer.append(dict(seed=s,origin=h['identity'],bundle=fingerprint([r,w,t,controls])))
    return answer


def check():
    src=[read(E/name) for name in ('ten.json','trace5.json','wire-ten.json','wtest-ten.json')]
    rows=verify(*src)
    mutations=[(0,0,'seed',-1),(0,0,'certificate.ledger',''),(0,2,'phase2.physical',None),
        (0,1,'phase2.input',None),(0,4,'network.expanded.otherCoasts',-1),
        (1,0,'sources.cosine',''),(1,0,'summary.cosine.0.below',-1),
        (2,1,'handoff.identity',''),(2,2,'handoff.integrated',True),(2,3,'geometry.nonCartesianMacroFaces',0)]
    for idx,case,prop,val in mutations:
        x=src[idx][case]
        parts=prop.split('.')
        for k in parts[:-1]:
            x=x[k]
        key=parts[-1]
        old=x[key]
        x[key]=val
        try:
            verify(*src)
        except AssertionError:
            pass
        else:
            raise AssertionError('escaped corruption '+prop)
        finally:
            x[key]=old
    assert verify(*src)==rows
    return dict(records=rows,negative=len(mutations),restored=True,
                maps=sha256((HOME/'atlas.pdf').read_bytes()).hexdigest())


if __name__=='__main__':
    print(json.dumps(check(),indent=1))
