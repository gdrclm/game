"""Fast checks of bound receipts. No physics runs."""
from pathlib import Path
import json
import sys
import hashlib
from check import records,load,DATA


def water(folder=None):
    roots=load(DATA.parent.parent/'atlas5/evidence/ten.json')
    wet,link,proj=[records(n) for n in ('motion','incidence','structural')]
    for old,v,l,r in zip(roots,wet,link,proj,strict=True):
        assert old['seed']==v['seed']==l['seed']==r['seed']
        assert old['certificate']['origin']==v['origin']==l['origin']==r['origin']
        assert v['capacity']>=v['liquid']>=v['neighbor']>=v['cross']>0
        assert v['edges']>=v['seam']>0 and v['seamLost']<=v['difference']
        assert len(v['samples'])==4 and all(b['largest']<=b['parentCells'] for b in v['samples'])
        assert v['seaCount']==r['seas']==r['missingStorm'] and r['groups']==l['groups']
        assert r['absentSparse']==r['withoutTime']==r['groups']
        assert r['oldNoRoute']==1 and r['oldCost06']==.4 and r['noMeasurement'] is None
        assert r['negatives']==12 and l['expanded']['groups']>=r['groups']-r['absentExpanded']
        if folder:
            from proof4 import fingerprint,unpack
            from ledger5 import content
            key=str(v['seed'])+'-'
            motion=load(folder/(key+'motion.json'))
            assert fingerprint(motion)==v['receipt']
            assert motion['fields']==content(unpack(folder/(key+'motion.npz')))
            for code,m in [('structural',r),('incidence',l)]:
                assert hashlib.sha256((folder/(key+code+'.json')).read_bytes()).hexdigest()==m['sha']
    assert sum(v['seaCount'] for v in wet)==133
    assert sum(u['absentExpanded'] for u in proj)==180
    assert sum(u['groups'] for u in link)==219
    runs=[v[t] for v in link for t in ('linked','expanded')]
    assert sum(r['routes'] for r in runs)==471
    assert sum(r['closed'] for r in runs)==3
    assert sum(r['wet'] for r in runs)==1495
    print('133 seas without storm substitution, 1495 measured sea legs, 471 routes, 219 local groups')


def air(folder=None):
    raw=records('air-1')
    a=raw['worlds']
    assert len(a)==2 and raw['replay']['receipt']==a[0]['origin'] and len(raw['replay']['keys'])==6
    for v,z,u,m,h in zip(a,records('solid')[:2],records('slope-controls'),records('layer-controls'),
                         records('profile-capacity'),strict=True):
        assert v['seed']==z['seed']==u['seed']==m['seed']==h['seed']
        assert v['surface']==z['seal']==u['surface']==m['surface']==h['surface']
        assert v['steps']==u['steps']==m['steps']==h['steps']
        assert v['reference']==z['origin']
        assert h['flow']==u['flow']['carrier']==m['flow']['carrier']
        assert v['total']<1.e-9 and v['phases']<1.e-8 and v['carrier']<1.e-10
        assert v['cfl']<=7/8 and v['disjoint']<v['ascents']
        assert all(t['residual']<1.e-8 for t in u['tests'])
        assert all(0<t['over']<t['rising'] and t['requested']>t['maximum'] for t in h['records'])
        for t in (u['positive'],m['positive'],m['reverse']):
            assert t['uniform']<1.e-12 and t['mass']<1.e-13 and t['negative']==6 and t['pathTests']==15
        if folder:
            from air_verify import MODE
            from proof4 import fingerprint
            base=folder/MODE
            key=str(v['seed'])
            assert fingerprint(load(base/(key+'.json')))==v['origin']
            assert fingerprint(load(base/(key+'-chronology.json')))==v['ledger']
    print('Two air controls and a full array replay. Saturated upper-box excess retained.')


if __name__=='__main__':
    if not __debug__:
        raise RuntimeError('run with assertions')
    folder=Path(sys.argv[1]) if len(sys.argv)>1 else None
    water(folder)
    air(folder)
    if len(sys.argv)>2:
        from air_verify import summary,rollback,Planet,check_span
        check_span()
        p=Planet()
        bp=records('air-1')
        measured=[summary(p,Path(sys.argv[2]),folder,r['seed']) for r in bp['worlds']]
        assert measured==bp['worlds']
        assert rollback(folder,measured[0]['seed'])==bp['replay']
        print('Physical sources, all intervals, retained controls, and replay verified')
