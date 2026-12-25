"""Fast cross-receipt checks. Optional argument checks *all* stored shoreline artifacts."""
import json
from pathlib import Path
import sys

HERE=Path(__file__).parent
DATA=HERE/'evidence'


def load(p):
    def bad(_):
        raise ValueError(f'non-finite record in {p}')
    return json.loads(p.read_bytes(),parse_constant=bad)


def records(name):
    return load(DATA/f'{name}.json')


def settled(folder=None):
    if folder:
        from proof4 import fingerprint
    old=load(HERE.parent/'atlas5'/'evidence'/'ten.json')
    coast=records('shore')
    local=records('locality')
    assert len(set(r['seed'] for r in coast))==10
    for ref,b,l in zip(old,coast,local,strict=True):
        assert ref['seed']==b['seed']==l['seed']
        assert ref['certificate']['origin']==b['physical']
        assert l['source']==b['shore']
        assert b['members']+b['single']==l['members']+l['ungrouped']==b['bodies']
        assert b['allFour']<=b['available']<=b['landings']
        assert l['localLinks']<=l['links']<=b['nearest']
        assert l['ocean']<=l['local'] and b['ocean']<=b['groups']
        assert l['hasOriginLink']<=l['local'] and b['negative']==5
        if folder:
            for tag,receipt in (('shore',b['shore']),('contacts',b['records']),('local',l['result'])):
                item=load(folder/f"{b['seed']}-{tag}.json")
                assert item['origin']==b['physical'] and item['seed']==b['seed']
                assert fingerprint(item)==receipt
    for rows,expected in [(coast,dict(bodies=1165,groups=339,landings=193599,allFour=130128)),
                          (local,dict(local=219,links=1114,localLinks=629,members=595))]:
        for k,v in expected.items():
            assert sum(r[k] for r in rows)==v,k
    ctrl=records('shores-test')
    assert all(ctrl[k] for k in ['duplicate','foreignSea','invalidKm','duplicateFamily'])
    print('10 physical roots, 1165 islands, 193599 landings, 219 common groups',
          '+ 30 stored files' if folder else '(receipts)')


def weather():
    w=records('wind-analogues')
    assert w['development']['events']['storm']['withEvent']==0
    assert w['development']['blocks']==3067
    wx=records('wind2')
    east,west=wx['tests'].values()
    raw={x['year']:x for x in records('blocks')}
    assert set(raw)=={2019,2020,2021}
    assert east['total']+west['total']==raw[2021]['blocks']==150552
    assert wx['training']==2*east['total']
    for sample in (east,west):
        c=sample['control']
        assert c['restored'] and len(c)==9
        for key in ('wind','pressure','T','vapour','latitude','season'):
            assert c[key]['excludedEqual'] and c[key]['distinct']
        assert sample['inside']==sample['inRange']['n']
        for field in ('gale','storm'):
            scores=sample['inRange']['scores'][field]
            assert 0<=scores['missed']<=scores['blocks']<=sample['inside']
            q=sample['coherence'][field]
            assert q['observed']['companionRate']>q['draw']['companionRate']
    assert west['inRange']['scores']['storm']['brier']>west['inRange']['scores']['storm']['unconditional']
    print('W1 incomplete storm sample, W2 spatial failure reproduced in both evaluation groups')


def water(folder=None):
    from hashlib import sha256
    old=load(HERE.parent/'atlas5'/'evidence'/'ten.json')
    hyd=records('water-physical')
    chain=records('water-chain')
    pairs=records('intersections')
    clock=records('cadence')
    assert clock['tests']['ordered']==81 and clock['tests']['invalid']==7
    targets=records('exposure')
    dry=records('dry')
    for ref,src,owner,x,z,t,d in zip(old,hyd,chain,pairs,clock['results'],targets,dry,strict=True):
        assert ref['seed']==src['seed']==owner['seed']==x['seed']==z['seed']==t['seed']==d['seed']
        assert ref['certificate']['origin']==src['origin']==owner['origin']==x['origin']==z['origin']==t['origin']
        assert src['support']==x['support']==owner['source']
        assert x['sha']==z['source']==t['support'] and d['source']==t['sha']
        assert src['land']==x['land']==t['land']==t['permanent']+t['allClosed']+t['someOpen']
        assert z['land']==d['all']==d['full']+d['lakeOnly']+len(d['partial'])
        assert d['full']<=d['seasonal'] and z['marine']==d['marine']==owner['scope']['marine']
        assert d['lakeOnly']==z['alwaysUnder'] and d['invalid']==6
        if folder:
            for k,h in [('water',src['support']),('intersections',x['sha']),('exposure',t['sha'])]:
                assert sha256((folder/f"{src['seed']}-{k}.json").read_bytes()).hexdigest()==h
    assert sum(a['regions'] for a in hyd)==24406 and sum(a['pairs'] for a in pairs)==51526
    print('10 seasonal bindings, 24406 catchments, 51526 intersections,',
          sum(d['full'] for d in dry),'continuous terrestrial carriers')


def synoptic():
    cfg=records('synoptic-cov')
    assert cfg['trainingYears']==[2019,2020] and cfg['developmentSites']==3129
    for name,y in [('wind3',2021),('wind-holdout',2018)]:
        w=records(name)
        assert w['version']==cfg['version'] and w['year']==y and w['restored']>0
        assert w['seed']==records('wind2')['seed'] and w['shape']==[150552,4,40]
        for sector in w['tests'].values():
            assert 0<sector['inside']<=sector['n']
            a=sector['scores']
            for key in ['observed','both','independent','space','time']:
                for v in ['gale','storm']:
                    c=a[key][v]
                    assert 0<=c['fraction']<=1 and 0<=c['blockRate']<=1
                    assert c['exceedances']<=sector['inside']*40
            # Single-factor controls, not a geographical admission rule.
            def adjacent(k):
                return a[k]['gale']['companion']['east1']['fraction']
            def across(k):
                return a[k]['gale']['timeAcross']['fraction']
            assert adjacent('both')>adjacent('time') and adjacent('space')>adjacent('independent')
            assert across('both')>across('space') and across('time')>across('independent')
    print('W3 independent time and space effects for gale conditions, 2021/2018')


def geology(folder=None):
    from hashlib import sha256
    old=records('water-physical')
    C=records('geophysical')
    G=records('geological')
    A=records('material')
    B=records('solid')
    M=records('ground')
    E=records('earth')
    R=records('barrier')
    for base,c,g,a,b,t,u,k in zip(old,C,G,A,B,M,E,R,strict=True):
        assert len({v['seed'] for v in (base,c,g,a,b,t,u,k)})==1
        assert len({v['origin'] for v in (base,c,g,a,b,k)})==1
        assert c['sha']==g['source'] and not g['strict']['intake']
        assert c['active']==a['oldActive'] and c['sources']==a['oldZones']
        assert a['oldActive']-a['falseSites']+a['newSites']==a['newActive']==b['active']
        assert a['oldZones']-len(a['ghosts'])+a['splits']==a['newZones']==b['newZones']
        assert b['oldOwnerExact'] and b['upper']==a['q'] and b['seal']==t['origin']
        assert abs(b['budget']['waterV'])<1.e-12 and max(b['budget'].values())<1.e-9
        assert b['physical']==t['physical'] and all(t['legacyInterface'].values())
        assert not b['differences']['sign'] and b['differences']['regionalSign']==0
        assert [d['quarter'] for d in k['quarters']]==[0,2]
        for d in k['quarters']:
            for n in ('1','2','4'):
                for mode in ('dry','moist'):
                    v=d['division'][n][mode]['values']
                    assert v['overdraw']==v['negative']==0 and max(v['vapourCFL'],v['airCFL'])<=1
    assert sum(len(v['ghosts']) for v in A)==120 and sum(v['falseSites'] for v in A)==147
    extra=records('ground-hold')
    assert [v['seed'] for v in extra]==[947044805,3521849061]
    for v,z in zip(M+extra,E+records('earth-hold'),strict=True):
        assert v['sha']==z['source'] and v['origin']==z['origin'] and v['seed']==z['seed']
        assert v['measured']['zones']==z['counts']['volcanicZones']
        assert v['measured']['mountains']==z['counts']['mountainSystems']
        assert v['measured']['sites']==z['sites'] and z['restore'] and z['rejected']==8
        if folder:
            for tag,key in [('ground',v['sha']),('ground-records',z['hash'])]:
                assert sha256((folder/f"{v['seed']}-{tag}.json").read_bytes()).hexdigest()==key
    print('10 archived and 2 independent inputs, 120 unsupported zones, 454 verified historic-root zones')


if __name__=='__main__':
    if not __debug__:
        raise RuntimeError('run with assertions')
    settled(Path(sys.argv[1]) if len(sys.argv)>1 else None)
    weather()
    water(Path(sys.argv[1]) if len(sys.argv)>1 else None)
    synoptic()
    geology(Path(sys.argv[1]) if len(sys.argv)>1 else None)
