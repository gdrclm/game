"""Check recorded controls cheaply or bind them to locally retained access rasters."""
from pathlib import Path
import sys
import json
from physical_access import E,read,states,contrast,read_access
from sill_verify import shadow
from duration import controls
from background import checks


def check(out=None):
    if not __debug__:
        raise RuntimeError('checks require assertions')
    a=read(E/'sill-2.json')
    assert a['shadow']==shadow(read(E/'sill-shadow.json'))
    assert controls()==read(E/'activity.json')
    checks()
    cases=states()
    w=read(E/'access-2.json')
    assert [r['seed'] for r in cases[:2]]==[2027808484,1168653571]
    assert len(cases)==5 and len(w['observed'])==5
    assert a['replay']['receipt']==cases[0]['origin'] and len(set(a['replay']['keys'].values()))==6
    terms,negative=0,0
    for j,(r,b) in enumerate(zip(cases,w['observed'],strict=True)):
        assert r['ledger']==b['clock'] and b['origin']==r['origin'] and r['steps']==b['n']
        assert r['total']<1.e-12 and r['phases']<1.e-7 and r['carrier']<1.e-10
        assert b['checks']['maxErrorKm']<=1.e-8 and b['checks']['reference']==24
        assert b['counts']['local']['ticks']+b['counts']['near']['ticks']==b['counts']['network']['ticks']
        assert b['counts']['newLocal']['ticks']<=b['counts']['movement']['ticks']
        if j<3:
            assert 0<r['audit']['stepsWithExcess']<r['ascents']==r['audit']['attempts']
            assert r['audit']['peakFraction']<=r['faceBound']<=1.
            assert len(r['endStocks'])==9 and min(r['endStocks'].values())>=0.
    for j,(r,u,h) in enumerate(zip(cases[:2],read(E/'vapour-slices.json'),read(E/'background.json'),strict=True)):
        assert r['seed']==u['seed']==h['seed'] and r['origin']==h['origin']
        assert h['targetExclusions']==9 and h['negative']==1
        assert h['all']['cases']==36*h['cells']==h['coast']['cases']+h['interior']['cases']
        assert h['all']['cases']==h['open']['cases']+h['fractional']['cases']+h['closed']['cases']
        assert h['extrapolatedActive']+h['distantActive']<=h['all']['active']
        base=cases[3+j]
        assert r['steps']==base['steps']==u['n'] and r['referenceLayer']==base['origin']
        assert r['surface']==base['surface']==u['surface'] and r['carrierKey']==u['flow']
        for k in u['cases']:
            assert max(k[t] for t in ('integral','direct','balance'))<1.e-10
            terms+=k['cases']
        negative+=u['negative']
        assert r['fromHomogeneous']['relativeL1']>0.
    assert cases[2]['steps']==2*cases[0]['steps'] and cases[2]['surface']==cases[0]['surface']
    assert cases[2]['carrierKey']==cases[0]['carrierKey']
    assert max(r['over'] for r in cases[2]['activityClock']['quarters'])>1.e-7
    assert terms==72 and negative==6
    if out:
        assert contrast(out,cases,w['observed'])==w
        for k in ('clock','n','fields','seed','origin','version'):
            try:
                read_access(out,cases[0],{**w['observed'][0],k:None})
            except ValueError:
                continue
            raise AssertionError('missing physical identity')
    return dict(worlds=2,comparisons=len(w['differences']),controls=terms,negative=negative,
        durationNegative=controls()['negative'],pulse=a['shadow']['cases'],
        paths=sum(b['checks']['reference'] for b in w['observed']),tamper=6 if out else None)


if __name__=='__main__':
    print(json.dumps(check(Path(sys.argv[1]) if len(sys.argv)>1 else None)))
