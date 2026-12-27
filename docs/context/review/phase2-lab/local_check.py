"""Join the small receipts in Git; optionally rebind the raw local outputs."""
from pathlib import Path
from hashlib import sha256
import sys
import json
from check import records,load,DATA


def bound(p,steps):
    assert isinstance(p['count'],int) and 0<=p['count']<=steps
    bits=bytearray(steps)
    last=-1
    for a,b in p['intervals']:
        assert 0<=a<b<=steps and a>last
        bits[a:b]=bytes([1])*(b-a)
        last=b
    assert sum(bits)==p['count']
    assert bool(bits[0])==p['crossingStart'] and bool(bits[-1])==p['crossingEnd']
    assert max([b-a for a,b in p['intervals']]+[0])==p['continuous']
    return set(i for i,v in enumerate(bits) if v)


def check(folder=None):
    raw=records('marine-pairs')
    projection=records('group-service')
    structural=records('structural')
    wet=records('motion')
    assert len(raw)==10
    for a,b,c,t in zip(raw,projection,structural,wet,strict=True):
        assert a['seed']==b['seed']==c['seed']==t['seed']
        assert a['origin']==b['physical']==c['origin']==t['origin']
        assert a['groups']==b['groups']==c['groups']==b['allTogether']
        assert a['noMacro']==a['localOnly']==b['noMacro']==c['absentExpanded']
        assert 0<b['min']<=b['max']<=1. and b['sometimesClosed']+b['allYear']<=b['groups']
        assert a['pairs']==b['pairs']==a['ever']==a['cores']
        assert a['negative']==5 and b['negative']==13 and a['waterStates']<=4*t['steps']
        sums=b['sums']
        assert sums['pairs']==sums['core']+a['dryGap']
        assert sums['matched']==a['lineSteps'] and sums['otherLanding']==a['additional']
        assert sums['bypass']==a['bypass'] and sums['pairs']==sum(sums[k] for k in
            ('matched','otherLanding','bypass','untraced'))
        if folder:
            for tag,v in [('marine-pairs',a),('group-service',b)]:
                data=(folder/(str(a['seed'])+'-'+tag+'.json')).read_bytes()
                assert sha256(data).hexdigest()==v['sha']
                x=json.loads(data)
                assert x['steps']==4*t['steps'] and x['physical']==a['origin']
    assert sum(a['groups'] for a in raw)==219 and sum(a['pairs'] for a in raw)==847
    bypass=records('bypass')
    assert sum(a['bypass'] for a in raw)==sum(x['missed'] for x in bypass)==905
    for r in bypass:
        original=next(x for x in raw if x['seed']==r['seed'])
        n=4*next(x['steps'] for x in wet if x['seed']==r['seed'])
        assert original['sha']==r['sha'] and r['origin']==original['origin']
        direct=bound(r['direct'],n)
        required=bound(r['same'],n)
        covered=direct.copy()
        for v in r['proof']:
            bypassed=v['shortestAtStep']
            assert bypassed['path'][:2]==r['initial']['path'][:2] and bypassed['path'][-2:]==r['initial']['path'][-2:]
            assert bypassed['km']>=r['initial']['km'] and v['step'] not in direct and len(v['closedParents'])
            active=bound(v['active'],n)
            new=bound(v['new'],n)
            assert v['step'] in new and new==active-covered and not (new&covered)
            covered|=new
        assert covered==required and r['negative']==6 and len(covered-direct)==r['missed']
    print('219 groups, 847 distinct pairs, 905 steps verified on wet alternatives, 186 negatives')


if __name__=='__main__':
    check(Path(sys.argv[1]) if len(sys.argv)>1 else None)
