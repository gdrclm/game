"""python ledger.py NEW_RAW OLD_RAW. Unpack matrix cases.jsonl as artifacts/<artifact-name>.jsonl.
Put primary reports, Chromium JSON and resume.cjs outputs directly in NEW_RAW.
"""
import json
from hashlib import sha256
from pathlib import Path
from collections import Counter
import sys

out = Path(__file__).parent
raw, old = map(Path, sys.argv[1:])
rev = '0839e8a67b1e39971b0e057d11c67d3a97d22fee'
policy = 'measured-suitability-v1'
version = 'worldgen-v1-c3'
pin = json.loads((out.parent/'selection/verification.json').read_text())
controls = [3224355349,1007421140,854949540,1205520015,3302511633,1739745302,1013904284,4083170950]

def digest(x):
    return sha256(json.dumps(x, sort_keys=True, separators=(',',':')).encode()).hexdigest()

def load(folder):
    cases, searches = {}, {}
    for path in sorted((folder/'artifacts').glob('c3-*.jsonl')):
        cohort = path.stem.split('-')[1]
        for line in path.read_text().splitlines():
            r = json.loads(line)
            if 'selection' in r:
                bucket, seed = searches, r['selection']['requestedSeed']
            else:
                assert r['deterministic'] and r['generationVersion']==version
                bucket, seed = cases, r['seed']
            group = bucket.setdefault(cohort,{})
            assert seed not in group
            group[seed] = r
    return cases, searches

def summarize(rows):
    return dict(n=len(rows), strict=sum(r['exported'] for r in rows),
                geographicPass=sum(r['admission']['eligible'] for r in rows),
                outcomes=Counter(r['status'] for r in rows),
                blockedPhase=Counter(r['phase'] for r in rows if not r['exported']),
                predicates=Counter(p['id'] for r in rows for p in (r.get('decision') or {}).get('predicates',[])))

def compare(r, s):
    for k in ['seed','generationVersion','exported','strictExport','packages','phase','phase1Reasons',
              'phase1Scores','scores','checks','message','reason','admission','phase2Data']:
        assert r.get(k)==s.get(k), (r['seed'], k)
    assert r.get('observation',{}).get('hashes')==s.get('observation',{}).get('hashes')

def index(r):
    a = r['admission']
    strict = r.get('exported',r.get('strictExport'))
    assert (r['status']=='accepted') == (strict and a['eligible'])
    assert a['eligible']==(not a['reasons'])
    row = dict(seed=r['seed'],status=r['status'],strict=strict,eligible=a['eligible'],
               connected=a['connected'],reasons=a['reasons'])
    if not strict:
        row['phase'] = r['phase']
        proof = r.get('decision')
        if r['status'] in ['geographic','retryable_gameplay']:
            assert proof['verified']
        proofs = dict(decision=proof,checks=r.get('checks'),error=r.get('message',r.get('reason')))
        key = str(r['seed'])
        assert evidence.setdefault(key,proofs)==proofs, key
    return row

def verify_search(log, previous):
    meta, attempts = log['selection'],log['attempts']
    seed = meta['requestedSeed']
    assert meta['algorithm']=='uint32-weyl-9e3779b9-v1' and meta['admissionVersion']=='geography-admission-v1'
    assert meta['retryPolicy']==policy and meta['generationVersion']==version
    assert len(attempts)==meta['cursor']
    assert [r['seed'] for r in attempts]==[(seed+i*0x9e3779b9)%2**32 for i in range(len(attempts))]
    assert all(r['retryPolicy']==policy and r['generationVersion']==version for r in attempts)
    assert all(r['status'] in ['geographic','retryable_gameplay'] for r in attempts[:-1])
    last=attempts[-1]
    expected={'accepted':'accepted','geographic':'cancelled','retryable_gameplay':'cancelled'}
    assert meta['status']==expected.get(last['status'],'stopped')
    assert meta['effectiveSeed']==(last['seed'] if meta['status']=='accepted' else None)
    if previous:
        assert len(attempts)>=previous['selection']['cursor']
        for before, after in zip(previous['attempts'],attempts):
            compare(before,after)
        if previous['selection']['status']=='accepted':
            assert meta['effectiveSeed']==previous['selection']['effectiveSeed']
    return dict(**meta, previous=previous and previous['selection'], attempts=list(map(index,attempts)))

before, prior = load(old)
after, searches = load(raw)
evidence = {}
for group,rows in after.items():
    if group in before:
        for seed,row in rows.items():
            compare(before[group][seed],row)
journals = {group:[verify_search(row,prior.get(group,{}).get(seed))
                   for seed,row in sorted(logs.items())] for group,logs in searches.items()}
for name,logs in journals.items():
    print(name,Counter(l['status'] for l in logs),sum(l['cursor'] for l in logs),[l['cursor'] for l in logs])
print('verified matrix rows',sum(map(len,after.values())))
assert len(list((raw/'artifacts').glob('c3-*.jsonl')))==36
assert set(after)==set(before)|{'retryControls','retryHoldout'}
for group in before:
    assert before[group].keys()==after[group].keys()
cases={seed:r for group in before if group!='transportControls' for seed,r in after[group].items()}
assert len(cases)==397 and digest([r['admission'] for _,r in sorted(cases.items())])==pin['admissionSHA256']
fresh=after['retryHoldout']
assert len(fresh)==16 and not fresh.keys() & cases.keys()
for group,n in [('transportControls',5),('admissionHoldout',16),('retryHoldout',16)]:
    assert len(searches[group])==n and searches[group].keys()==after[group].keys()
all_first=cases | after['transportControls'] | after['retryControls'] | fresh
for seed in controls:
    assert all_first[seed]['status']=='retryable_gameplay'
    assert all_first[seed]['decision']['verified']
assert all_first[3224355349]['decision']['predicates'][0]['actual']==0.28812853676745054
for seed in [42,3224355349]:
    local=json.loads((raw/f'resume-{seed}.json').read_text())
    if seed==42:
        journals['local']=[verify_search(local,json.loads((old/'real-42.json').read_text()))]
    else:
        assert local==searches['transportControls'][seed]
summary={name:summarize(list(rows.values())) for name,rows in [('prior',cases),('fresh',fresh)]}
print(summary)
rows=[index(r) for seed,r in sorted(all_first.items())]
print('control results',[(s,all_first[s]['admission']['eligible']) for s in controls])
for row in [r for group in after.values() for r in group.values()]:
    assert index(row)==index(all_first[row['seed']])
# --local-recovery records diagnostics of the last intervention in phase2Data.
# Compare the same intervention across versions, and the unchanged original
# package against the ordinary matrix run. Do not mix the two diagnostic axes.
supplemental = {r['seed']:r for r in map(json.loads,(raw/'supplemental.jsonl').read_text().splitlines())}
assert set(supplemental)=={3271942068,1205520015,2638811423}
for r in map(json.loads,(old/'supplemental.jsonl').read_text().splitlines()):
    current = supplemental[r['seed']]
    compare(r,current)
    assert current['deterministic'] and current.get('locality')==r.get('locality')
    base = all_first[r['seed']]
    for key in ['packages','admission','exported','reason','checks','decision','status']:
        assert current.get(key)==base.get(key)
    assert current['observation']['hashes']==base['observation']['hashes']
for group in ['admissionHoldout','transportControls','retryHoldout']:
    for seed,log in searches[group].items():
        first=log['attempts'][0]
        assert first['admission']==after[group][seed]['admission']
        assert index(first)==index(after[group][seed])
assert len(pin['mandatory'])==49
mandatory=summarize([all_first[s] for s in pin['mandatory']])
print('mandatory',mandatory)
def report(name):
    return json.loads((raw/f'worldgen-{name}.json').read_text())

legacy=report('foundation-report')
assert legacy['revision']==rev and legacy['diagnosticPassed'] and len(legacy['checks'])==34
assert all(r['pass'] for r in legacy['checks'])
c3=json.loads((out.parent/'f8t/closure/independent-datum/c3-adoption-verification.json').read_text())
assert {str(r['seed']):r['hashes'] for r in legacy['seeds']}==c3['legacyMandatoryPackageHashes']
extras={}
for name in pin['legacyOtherCohorts']:
    data=report(name)
    assert data['revision']==rev and data['diagnosticPassed']
    extras[name]=[r['seed'] for r in data['seeds']]
assert extras==pin['legacyOtherCohorts']
causal=report('c3-causal-coverage')
assert causal['revision']==rev and len(causal['checks'])==34 and causal['checks']==pin['c3Checks']
assert [r['name'] for r in causal['checks'] if not r['pass']]==['Recovery locality on seed 16908799']
assert report('independent-locality')==pin['locality']
assert report('c3-transport-adoption')==pin['transport']
for name in ['independent-datum','measured-port-roles','seed-report']:
    assert report(name)==json.loads((old/f'worldgen-{name}.json').read_text())
browser=json.loads((raw/'browser.json').read_text())
assert browser['revision']==rev and browser['foundation']['storageUnchanged']
assert browser['foundation']['policyCheck']==['cancelled',1,policy,'retryable_gameplay',0.28812853676745054]
assert all(t['failed']==0 and not t['pageErrors'] for t in browser['tests'])
assert not browser['gameBoot']['pageErrors']
def snapshots(rows):
    return {seed:dict(hashes=row['observation']['hashes'],packages=row.get('packages'),
                      strict=row['exported'],reason=row.get('reason')) for seed,row in sorted(rows.items())}
assert digest(snapshots(cases))==digest(snapshots({s:r for k in before if k!='transportControls' for s,r in before[k].items()}))
def save(name,data):
    (out/(name+'.json')).write_text(json.dumps(data,ensure_ascii=False,indent=1)+'\n')

save('attempts',dict(revision=rev,searches=journals,evidence=dict(sorted(evidence.items()))))
save('verification',dict(revision=rev,policy=policy,ci=[48934118123,48934118099],
    baseline=pin['revision'], matchedStrictAndHashRows=len(cases),priorDigest=digest(snapshots(cases)),
    admissionSHA256=pin['admissionSHA256'],summary=summary,mandatory=mandatory,controls=controls,
    supplementalLocality={s:r.get('locality') for s,r in supplemental.items()},
    fresh=snapshots(fresh), legacyPackages=len(legacy['seeds']), legacyChecks=len(legacy['checks']),
    legacyOtherCohorts=extras, c3Checks=causal['checks'], matchedControls=['locality','transport','independent-datum','measured-port-roles','seed-report'],
    browser=browser, resumedAfter={'3224355349':1,'42':3}, cases=rows))
