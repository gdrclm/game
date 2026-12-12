"""Reconcile raw primary and replay reports. See README.md for layout."""
from collections import Counter
import csv
import gzip
import json
from hashlib import sha256
from pathlib import Path
import sys
import numpy as np
from forms import describe,decode

here=Path(__file__).parent
raw,old=map(Path,sys.argv[1:])
rev='c179539ac4284f347db52cb7e380f991acf5e5fa'
policy='measured-suitability-v1'
versions=['worldgen-v1-c3','worldgen-v1-06a-finite-contact']
pin=json.loads((here.parent/'retry/verification.json').read_text())
selection=json.loads((here.parent/'selection/verification.json').read_text())
prior=sum(selection['cohorts'].values(),[])+list(map(int,pin['fresh']))
fresh=[(i<<28)+(int(sha256(f'Paths/Mainland/06A/v1/{i}'.encode()).hexdigest()[:8],16)&0xfffffff) for i in range(16)]
assert len(set(prior+fresh))==429 and len(prior)==413
cases=[{},{}]
logs=[{},{}]

def load(path):
    return list(map(json.loads,path.read_text().splitlines()))

def packed(name,records):
    body=''.join(json.dumps(r,separators=(',',':'),ensure_ascii=False)+'\n' for r in records)
    (here/(name+'.jsonl.gz')).write_bytes(gzip.compress(body.encode(),mtime=0))

def compare():
    files=sorted((raw/'ci').glob('c3-*.jsonl'))
    assert len(files)==36
    total=0
    for path in files:
        rows=load(path)
        # Compare the entire historical payload, including every attempt.
        # Only the new read-only morphology observation can be additional.
        previous=load(old/'artifacts'/path.name)
        assert len(rows)==len(previous)
        for r,p in zip(rows,previous):
            if 'observation' in r:
                obs=r['observation']
                m=obs.pop('morphology')
                assert r['deterministic']
                assert r==p,(path,r['seed'])
                obs['morphology']=m
                total+=1
            else:
                assert r==p
        ingest(rows,0)
    files=sorted((raw/'ci').glob('mainland-*.jsonl'))
    assert len(files)==37
    for path in files:
        ingest(load(path),1)
    return total

def ingest(rows,group):
    for r in rows:
        if 'selection' in r:
            info=r['selection']
            assert info['generationVersion']==versions[group] and info['retryPolicy']==policy
            seed=info['requestedSeed']
            assert seed not in logs[group]
            logs[group][seed]=r
            attempts=r['attempts']
            assert [a['seed'] for a in attempts]==[(seed+i*0x9e3779b9)%2**32 for i in range(info['cursor'])]
            for a in attempts[:-1]:
                assert a['status'] in ['geographic','retryable_gameplay']
            if info['status']=='accepted':
                assert attempts[-1]['status']=='accepted' and attempts[-1]['seed']==info['effectiveSeed']
            elif info['status']=='cancelled':
                assert len(attempts)==32
            else:
                assert info['status']=='stopped'
        else:
            group_id=versions.index(r['generationVersion'])
            s=r['seed']
            if s in fresh: assert r['deterministic']
            if group_id!=group: assert group==1 and s in fresh
            existing=cases[group_id].setdefault(s,r)
            if existing!=r:
                # Transport controls add route witnesses and intervention diagnostics.
                assert group_id==0 and s in selection['cohorts']['known']
                for key in ['packages','admission','decision','status','checks','exported','reason']:
                    assert existing.get(key)==r.get(key)
                for key in ['hashes','morphology']:
                    assert existing['observation'][key]==r['observation'][key]

def describe_row(r):
    a=r['admission']
    obs=r['observation']
    m=obs['morphology']
    assert (r['exported'] and a['eligible'])==(r['status']=='accepted')
    if r['exported']:
        assert r['phase2Data']['causalSourceReplay']=='pass'
        assert a['mountains'] and a['passages'] and len(r['packages'])==3
    elif r['status'] in ['geographic','retryable_gameplay']:
        assert r['decision']['verified']
    mask=decode(m['mask'])
    before=decode(m['before'])
    shape=describe(mask)
    assert a['minimumLandCells']==819
    assert sorted(b['area'] for b in shape['bodies'])==sorted(b['landCells'] for b in a['continents'])
    i=versions.index(r['generationVersion'])
    assert all(v<2e-6 if i else v>.99999 for v in m['axes'])
    return dict(seed=r['seed'],version=r['generationVersion'],strict=r['exported'],eligible=a['eligible'],
        status=r['status'],phase=r.get('phase'),reason=r.get('reason'),decision=r.get('decision'),
        admission={k:v for k,v in a.items() if k not in ('bodies','seas')},
        scores=obs['phase1Scores'],phase2=r.get('phase2Data'),hashes=obs['hashes'],packages=r.get('packages'),
        inventory=obs['water']['inventory']['equivalentDepth'],datum=obs['water']['inventory']['cutoff'],
        morphology=m,signChanges=int(np.sum(mask!=before)),**shape)

def quantiles(values):
    return np.percentile(values,[10,50,90]).tolist() if len(values) else None

def stats(batch):
    bodies=[b for row in batch for b in row['bodies']]
    pairs=[p for row in batch for p in row['pairs']]
    axes=[v for r in batch for v in r['morphology']['axes']]
    a=[r['admission'] for r in batch]
    return dict(n=len(batch),strict=sum(r['strict'] for r in batch),geography=sum(r['eligible'] for r in batch),
        status=Counter(r['status'] for r in batch),failure=Counter(p['code'] for d in a for p in d['reasons']),
        mountains=sum(bool(d['mountains']) for d in a),passages=sum(bool(d['passages']) for d in a),
        supported=sum(d['supportedBodyCount']>=2 for d in a),
        islands={k:sum(d[k]>=30 for d in a) for k in ['shaped','landed','connected']},
        plateLines=len(axes),errorRange=[min(axes),max(axes)],abrasion=quantiles([r['signChanges'] for r in batch]),
        worldsTouchingFrame=sum(any(b['border'] for b in r['bodies']) for r in batch),
        strictPredicates=Counter(p['id'] for r in batch for p in (r['decision'] or {}).get('predicates',[])),
        bodies=len(bodies),atBorder=sum(b['border'] for b in bodies),pairs=len(pairs),
        worldsWithPairs=sum(bool(r['pairs']) for r in batch),
        metric={k:quantiles([b[k] for b in bodies]) for k in ['area','elongation','orientation','perimeter','p4','pOverA','compactness','curvature4','curvature8','straight12']},
        interiorElongation=quantiles([b['elongation'] for b in bodies if not b['border']]),
        pairIoU=quantiles([p['iou64'] for p in pairs]),
        worldMaxIoU=quantiles([max(p['iou64'] for p in r['pairs']) for r in batch if r['pairs']]),
        scaleDifference=quantiles([abs(p['iou64']-p['iou32']) for p in pairs]))

def paired(rows,seeds):
    groups=[[rows[s][i] for s in seeds] for i in (0,1)]
    common=[s for s in seeds if all(r['pairs'] for r in rows[s])]
    def similarity(row):
        return max(p['iou64'] for p in row['pairs'])
    diff=[similarity(rows[s][1])-similarity(rows[s][0]) for s in common]
    same_two=[similarity(b)-similarity(a) for a,b in zip(*groups) if len(a['bodies'])==len(b['bodies'])==2]
    return dict(twoVsTwo=dict(n=len(same_two),higher=sum(d>0 for d in same_two),delta=quantiles(same_two)),
        c3=stats(groups[0]),finite=stats(groups[1]),comparable=len(common),deltaIoU=quantiles(diff),
        lower=sum(d<0 for d in diff),higher=sum(d>0 for d in diff),
        gainedPair=sum(not a['pairs'] and bool(b['pairs']) for a,b in zip(*groups)),
        lostPair=sum(bool(a['pairs']) and not b['pairs'] for a,b in zip(*groups)),
        hashTransitions={k:Counter(('same' if a['hashes'][k]==b['hashes'][k] else 'changed')
            if k in a['hashes'] and k in b['hashes'] else 'onlyC3' if k in a['hashes'] else
            'onlyFinite' if k in b['hashes'] else 'absent' for a,b in zip(*groups))
            for k in sorted({k for g in groups for r in g for k in r['hashes']})},
        transition=Counter(a['status']+' -> '+b['status'] for a,b in zip(*groups)))

def verify_primary():
    def report(name,directory=raw):
        return json.loads((directory/('worldgen-'+name+'.json')).read_text())
    legacy=report('foundation-report')
    assert legacy['revision']==rev and legacy['diagnosticPassed'] and len(legacy['checks'])==34
    assert all(c['pass'] for c in legacy['checks'])
    for name in ['foundation-report',*pin['legacyOtherCohorts']]:
        a,b=report(name),report(name,old)
        assert a['revision']==rev and a['diagnosticPassed']
        assert [(r['seed'],r['hashes']) for r in a['seeds']]==[(r['seed'],r['hashes']) for r in b['seeds']]
    assert len(legacy['seeds'])==49
    causal=report('c3-causal-coverage')
    assert causal['revision']==rev and causal['checks']==pin['c3Checks']
    for name in pin['matchedControls']:
        file={'locality':'independent-locality','transport':'c3-transport-adoption'}.get(name,name)
        assert report(file)==report(file,old)
    browser=json.loads((raw/'browser.json').read_text())
    assert browser['revision']==rev and browser['foundation']['storageUnchanged']
    assert browser['foundation']['mainland'][0]==versions[1]
    assert all(t['failed']==0 and not t['pageErrors'] for t in browser['tests']) and not browser['gameBoot']['pageErrors']
    return dict(legacy=[len(legacy['seeds']),len(legacy['checks'])],other=pin['legacyOtherCohorts'],
        causal=[c['name'] for c in causal['checks'] if not c['pass']],controls=pin['matchedControls'],browser=browser)

if __name__=='__main__':
    total=compare()
    assert len(logs[0])==37 and logs[0].keys()==logs[1].keys()
    report=dict(revision=rev,baseline=pin['revision'],ci=[48965669090,48965669078,48965669188],
        policy=policy,versions=versions,matchedRawHistoricalRows=total,freshSeeds=fresh)
    assert set(cases[1])==set(prior+fresh)
    rows={}
    for s in prior+fresh:
        a,b=rows[s]=[describe_row(g[s]) for g in cases]
        assert a['inventory']==b['inventory']
        for k in ['initial','plates','motion','contacts','material']:
            assert a['morphology']['sourceHashes'][k]==b['morphology']['sourceHashes'][k],(s,k)
    report.update(prior=paired(rows,prior),fresh=paired(rows,fresh),
                  mandatory=paired(rows,selection['mandatory']))
    report['searches']=[]
    for i,group in enumerate(logs):
        for seed,log in group.items():
            first=log['attempts'][0]
            if seed in rows:
                assert first['status']==rows[seed][i]['status']
                assert first['admission']==cases[i][seed]['admission']
        report['searches'].append(dict(status=Counter(r['selection']['status'] for r in group.values()),
            attempts=sum(len(r['attempts']) for r in group.values()),
            lengths=Counter(len(r['attempts']) for r in group.values()),
            dispositions=Counter(a['status'] for r in group.values() for a in r['attempts'])))
    supplemental=load(raw/'supplement.jsonl')
    assert all(r['deterministic'] for r in supplemental)
    assert {r['seed'] for r in supplemental}==set(cases[0])-set(rows)=={1205520015,1013904284,4083170950,2638811423}
    checks=[]
    for r in supplemental:
        c3,finite=map(describe_row,[cases[0][r['seed']],r])
        assert c3['inventory']==finite['inventory']
        for k in ['initial','plates','motion','contacts','material']:
            assert c3['morphology']['sourceHashes'][k]==finite['morphology']['sourceHashes'][k]
        checks.extend([c3,finite])
    packed('supplement',checks)
    report['supplement']=[{k:r[k] for k in ('seed','version','status','strict','eligible','reason')} for r in checks]
    report['resumed']=json.loads((raw/'resumed.json').read_text())
    assert report['resumed']['historyMatches'] and report['resumed']['selection']==logs[1][2669819080]['selection']
    report.update(verify_primary())
    packed('measurements',(r for pair in rows.values() for r in pair))
    packed('searches',(log for group in logs for _,log in sorted(group.items())))
    with (here/'worlds.csv').open('w',newline='') as f:
        writer=csv.writer(f,lineterminator='\n')
        writer.writerow(['seed','sample','version','strict','geography','status','bodies','supported','mountains','passages',
            'shaped','landed','connected','maxIoU64','geographyReasons','strictFailure'])
        for s,pair in rows.items():
            for r in pair:
                a=r['admission']
                writer.writerow([s,'prior' if s in prior else 'fresh',r['version'],int(r['strict']),int(r['eligible']),
                    r['status'],len(r['bodies']),a['supportedBodyCount'],len(a['mountains']),len(a['passages']),
                    a['shaped'],a['landed'],a['connected'],max([p['iou64'] for p in r['pairs']],default=''),
                    '|'.join(p['code'] for p in a['reasons']),r['reason']])
    (here/'verification.json').write_text(json.dumps(report,indent=1,ensure_ascii=False)+'\n')
