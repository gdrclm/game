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


if __name__=='__main__':
    if not __debug__:
        raise RuntimeError('run with assertions')
    settled(Path(sys.argv[1]) if len(sys.argv)>1 else None)
    weather()
