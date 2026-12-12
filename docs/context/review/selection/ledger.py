"""Reconcile unpacked CI cases, primary JSON reports and local replays. No generator inputs."""
from collections import Counter
import hashlib
import json
from pathlib import Path
import sys

raw = Path(sys.argv[1])
out = Path(__file__).parent
pin = json.loads((out.parent/'f8t/closure/independent-datum/c3-adoption-verification.json').read_text())
revision = 'dd56b30510252a7f79d9017a71c4046aeb15fbb0'
version = 'worldgen-v1-c3'
digest = lambda x: hashlib.sha256(json.dumps(x, sort_keys=True, separators=(',', ':')).encode()).hexdigest()

def compact(r):
    a = r['admission']
    assert a['eligible'] == (not a['reasons'])
    strict = r.get('exported', r.get('strictExport'))
    assert (r['status'] == 'accepted') == (strict and a['eligible'])
    assert r['status'] in ['accepted', 'geographic', 'gameplay']
    value = dict(seed=r['seed'], strict=strict, eligible=a['eligible'], status=r['status'],
                 landAndPatch=[[b['landCells'], b['largestContinentalPatchCells']] for b in a['continents']],
                 parents=len(a['physicalParents']), mountains=len(a['mountains']), passages=len(a['passages']),
                 shaped=a['shaped'], landed=a['landed'], connected=a['connected'],
                 transit=sum(len(sea['transitIds']) for sea in a['seas']),
                 reasons=[reason['code'] for reason in a['reasons']])
    if not strict:
        value['phase'] = r['phase']
    if r['status'] == 'gameplay':
        value.update(phase1Reasons=r.get('phase1Reasons'), checks=r.get('checks'),
                     scores=r.get('scores', r.get('phase1Scores')), error=r.get('reason', r.get('message')))
    return value

def read_lines(path):
    return [json.loads(line) for line in path.read_text().splitlines()]

def verify_selection(log):
    meta = log['selection']
    attempts = log['attempts']
    seed = meta['requestedSeed']
    assert meta['algorithm'] == 'uint32-weyl-9e3779b9-v1' and meta['admissionVersion'] == 'geography-admission-v1'
    assert len(attempts) == meta['cursor']
    assert [r['seed'] for r in attempts] == [(seed+i*0x9e3779b9) % 2**32 for i in range(len(attempts))]
    assert all(r['generationVersion'] == meta['generationVersion'] for r in attempts)
    assert all(r['status'] == 'geographic' for r in attempts[:-1])
    assert meta['status'] == {'accepted':'accepted', 'gameplay':'stopped', 'geographic':'cancelled'}[attempts[-1]['status']]
    assert meta['effectiveSeed'] == (attempts[-1]['seed'] if meta['status']=='accepted' else None)
    if meta['generationVersion'] == version:
        first = cases.get(seed, repeats.get(seed))
        assert first and first['admission'] == attempts[0]['admission'] and first['status'] == attempts[0]['status']
    return {**meta, 'attempts':[compact(row) for row in attempts]}

cases, repeats, fresh, groups, searches = {}, {}, set(), {}, {}
sizes = {name:len(rows) for name,rows in pin['cases'].items()} | {'admissionHoldout':16}
for cohort, n in sizes.items():
    rows, logs = {}, []
    for path in sorted((raw/'artifacts').glob(f'c3-{cohort}-*.jsonl')):
        for row in read_lines(path):
            if 'selection' in row:
                logs.append(row)
                continue
            seed = row['seed']
            assert seed not in rows and row['generationVersion'] == version and row['deterministic']
            a, obs = row['admission'], row['observation']
            assert a['connected'] == (obs['model'].get('islandCapacity') or 0)
            assert a['supportedBodyCount'] >= 0 and (a['supportedBodyCount'] >= 2) == obs['model']['continentalSupport']
            if cohort == 'admissionHoldout':
                fresh.add(seed)
            else:
                prior = pin['cases'][cohort][str(seed)]
                assert prior['sourceHashes'] == obs['hashes'] and prior['strictExport'] == row['exported']
                assert prior.get('reason') == row.get('reason') and prior.get('packageHashes') == row.get('packages')
            rows[seed] = row
    assert len(rows)==n, (cohort, len(rows), n)
    if cohort == 'transportControls':
        repeats = rows
    else:
        assert not cases.keys() & rows.keys()
        cases.update(rows)
        groups[cohort] = sorted(rows)
    if cohort in ('admissionHoldout', 'transportControls'):
        assert sorted(log['selection']['requestedSeed'] for log in logs) == sorted(rows)
        searches[cohort] = sorted(map(verify_selection, logs), key=lambda r:r['requestedSeed'])
assert len(cases)==397 and len(fresh)==16
for seed, row in repeats.items():
    if seed in cases:
        assert cases[seed]['admission'] == row['admission']
supplemental = {row['seed']:row for row in read_lines(raw/'supplemental.jsonl')}
for earlier in pin['supplementalReplays']:
    row = supplemental[earlier['seed']]
    assert row['deterministic'] and row['observation']['hashes'] == earlier['sourceHashes']
    assert row['exported'] == earlier['exported'] and row.get('checks') == earlier.get('checks')
mandatory = {s:(cases | supplemental)[s] for s in map(int,pin['mandatoryC3'])}
assert len(mandatory)==49
searches['local'] = [verify_selection(json.loads((raw/f'real-{i}.json').read_text())) for i in (0,42)]
long_run = verify_selection(json.loads((raw/'real-424999842.json').read_text()))
assert long_run == next(log for log in searches['transportControls'] if log['requestedSeed'] == 424999842)
searches['legacyFirstAttempt'] = list(map(verify_selection, read_lines(raw/'legacy.jsonl')))
for name, group in searches.items():
    print(name, Counter(r['status'] for r in group), 'attempts', sum(r['cursor'] for r in group),
          'counts', [r['cursor'] for r in group])
def summarize(rows):
    return dict(count=len(rows), strict=sum(r['exported'] for r in rows), eligible=sum(r['admission']['eligible'] for r in rows),
                outcomes=Counter(r['status'] for r in rows), failures=Counter(r['phase'] for r in rows if r['status']=='gameplay'),
                reasons=Counter(item['code'] for r in rows for item in r['admission']['reasons']))
summary = {name:summarize(rows) for name,rows in [('prior',[r for s,r in cases.items() if s not in fresh]),
    ('fresh',[cases[s] for s in sorted(fresh)]), ('mandatory',list(mandatory.values()))]}
assert all(cases[s]['admission'] == r['admission'] for s,r in supplemental.items() if s in cases)
print(summary)
print('stops',[(seed,r['phase']) for seed,r in cases.items() if r['status']=='gameplay'])
assert not fresh.intersection(supplemental)
maps = {}
for seed in [2027808484,1168653571,1541067307,2027109451]:
    data = json.loads((raw/f'{seed}.json').read_text())
    if seed in cases:
        assert cases[seed]['admission'] == data['admission']
        assert data['hashes'] == [cases[seed]['observation']['hashes'][k] for k in ('final','regional')]
    else:
        if seed == 2027109451:
            attempts = [r for p in (raw/'artifacts').glob('c3-admissionHoldout-*.jsonl') for r in read_lines(p)
                        if r.get('selection', {}).get('requestedSeed') == 2118533150][0]['attempts']
        else:
            attempts = json.loads((raw/'real-0.json').read_text())['attempts']
        assert attempts[-1]['seed'] == seed and data['admission'] == attempts[-1]['admission']
    maps[seed] = data['hashes']
legacy = json.loads((raw/'worldgen-foundation-report.json').read_text())
assert legacy['revision'] == revision and legacy['diagnosticPassed'] and len(legacy['checks'])==34
assert all(r['pass'] for r in legacy['checks'])
assert {str(r['seed']):r['hashes'] for r in legacy['seeds']} == pin['legacyMandatoryPackageHashes']
extras = {}
for name in ['critical-regression', 'plate-contact', 'residual-geography', 'residual-recovery']:
    data = json.loads((raw/f'worldgen-{name}.json').read_text())
    assert data['revision']==revision and data['diagnosticPassed']
    extras[name]=[row['seed'] for row in data['seeds']]
causal = json.loads((raw/'worldgen-c3-causal-coverage.json').read_text())
assert causal['revision']==revision and len(causal['checks'])==34
assert [r['name'] for r in causal['checks'] if not r['pass']]==['Recovery locality on seed 16908799']
locality = json.loads((raw/'worldgen-independent-locality.json').read_text())
transport = json.loads((raw/'worldgen-c3-transport-adoption.json').read_text())
assert locality == pin['equivalentEligibleLocalRecovery'] and transport == pin['transport']
browser = json.loads((raw/'browser.json').read_text())
assert browser['revision']==revision and browser['foundation']['storageUnchanged']
report = dict(revision=revision, generationVersion=version, admissionVersion='geography-admission-v1',
              ci=[48930796535,48930796656], cohorts=groups, summary=summary, mandatory=sorted(mandatory),
              resumedAfter={0:3, 424999842:5}, legacyPackageMatches=len(legacy['seeds']), legacyChecks=[r['name'] for r in legacy['checks']],
              legacyOtherCohorts=extras, c3Checks=causal['checks'], browser=browser,
              locality=locality, transport=transport,
              atlasSHA256=hashlib.sha256((out/'atlas.pdf').read_bytes()).hexdigest(), mapHashes=maps,
              freshHashes={s:cases[s]['observation']['hashes'] for s in sorted(fresh)},
              admissionSHA256=digest([r['admission'] for _,r in sorted(cases.items())]),
              cases=[compact(r) for _,r in sorted(cases.items())], supplemental=[compact(r) for r in supplemental.values()])
(out/'verification.json').write_text(json.dumps(report,ensure_ascii=False,indent=1)+'\n')
(out/'attempts.json').write_text(json.dumps(searches,ensure_ascii=False,indent=1)+'\n')
