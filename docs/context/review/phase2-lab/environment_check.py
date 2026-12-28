"""Fast evidence join. Optional second pass over the five saved calendars, without resimulation."""
from pathlib import Path
import numpy as np
import sys
from environment_contrast import current,compare,PAIRS,E,read,states,take,membership


def verify(env,scopes,domains,delta,cuts,worlds,clock):
    assert [len(t) for t in (env,scopes,domains,worlds,clock)]==[5]*5
    assert len(delta)==len(cuts)==3
    for a,s,r,m,t in zip(env,scopes,domains,worlds,clock,strict=True):
        assert a['origin']==m['origin']==s['origin']==r['origin']==t['origin']
        assert a['seed']==s['seed']==r['seed']==m['seed']==t['seed']
        cert=a['certificate']
        assert cert['steps']==m['steps']==t['n']==a['n']
        assert cert['stone']==m['surface'] and cert['ledger']==m['ledger']
        assert a['input']==r['input'] and a['support']==s['pairs']['support']
        assert s['dry']['support']==s['pairs']['sha']
        assert a['land']==s['dry']['land']==s['pairs']['land']==t['totalLand']
        assert r['physical']['exposed']==s['pairs']['pairs']
        assert a['integralError']<1.e-12
        g=r['gate']
        assert g['accepted']==['continents','mountainSystems','volcanicZones','riverBasins','climateBands','reliefRegions']
        assert len(g['missing'])==6 and g['incomplete']==a['seas']
        assert g['block']['byCode']==dict(missing_required_root_support=1,
            missing_required_root_record_collection=6,invalid_macro_record=a['seas'])
        assert not any(g['block'][k] for k in ('macro','intake','export','import','handoff'))
        assert r['unreadStorm']
    for (a,b),d,q in zip(PAIRS,delta,cuts,strict=True):
        assert [q['a'],q['b']]==[a,b] and len(set(q['guards']))==len(q['guards'])==15
        c=q['contrast']
        assert len(set(c['corners']))==4 and c['unchanged']
        assert d['initial']==c['start']==env[a]['origin'] and d['final']==c['finish']==env[b]['origin']
        assert d['fromHash']==domains[a]['hash'] and d['toHash']==domains[b]['hash']
        assert d['land']==env[b]['land']==c['land'] and d['land']+d['sea']==32768
        assert d['dry']['both']+d['dry']['lost']==scopes[a]['dry']['permanent']
        assert d['dry']['both']+d['dry']['gained']==scopes[b]['dry']['permanent']
        for k,r in d['changedMembers'].items():
            assert (r>0)==(k=='climate')
        for k,f in d['groups'].items():
            for key,stats in f.items():
                assert 0<=stats['increase']<=stats['changed']<=stats['count']<=d['land']
                if k in ('historical','terrain'):
                    assert stats['changed']==0
                if k in ('food','scarcity'):
                    cut=c['results'][key]
                    assert sum(cut['counts'])==d['land'] and sum(cut['counts'][4:])==stats['changed']
                    assert abs(cut['absolute'][4]-stats['meanAbs'])<1.e-12
        for scope,v in d['climateMembership'].items():
            assert all(len(u)==8 and sum(u)==d[scope] for u in v.values())
    return True


def main():
    m=[read(E/(k+'.json')) for k in ('environments','environments-scope','environment-domains',
           'environment-delta','environment-probe')]+[states(),read(E/'access-2.json')['observed']]
    assert verify(*m)
    for i,k in enumerate(('origin','origin','input','initial','a')):
        obj=m[i][0]
        old=obj[k]
        obj[k]=None
        try:
            verify(*m)
        except AssertionError:
            pass
        else:
            raise RuntimeError('mixed receipt accepted')
        finally:
            obj[k]=old
    assert verify(*m)
    assert np.array_equal(membership(np.array([1,1,2,-1]),np.array([2,2,1,-1])),[False]*4)
    assert np.array_equal(membership(np.array([1,1,2,-1]),np.array([1,2,2,-1])),[True]*3+[False])
    try:
        take(b'{}',m[2][0]['hash'])
    except ValueError:
        pass
    else:
        raise RuntimeError('changed bytes')
    if len(sys.argv)>1:
        rows=current(Path(sys.argv[1]))
        assert [compare(rows[a],rows[b]) for a,b in PAIRS]==m[3]
    print('5 physical states, 3 crossed contrasts, 45 mixed inputs, 6 receipts and relabelling checked')


if __name__=='__main__':
    main()
