"""Reconcile immutable strict packages, observed sidecar calls and both rejections."""
from pathlib import Path
import json,sys
from pin import BASE,PAIRS


def load(f):
    return json.loads(f.read_bytes())


def audit(d,t,i):
    a=load(BASE/'evidence/integration.json')[i]
    seed=str(a['seed'])
    previous=a['intervention']
    def read(root,k):
        return load(root/'causal-slip'/'i'/f'{seed}-{k}.json')
    l=read(d,'result')
    assert l['status']==a['baseline']['status']
    assert read(d,'evidence')==a['baseline']['evidence']
    assert l['admission']['eligible']==a['baseline']['admission']['eligible']
    assert l['admission']['reasons']==a['baseline']['admission']['reasons']
    obs=load(t/'wall-v'/(seed+'.json'))
    w=PAIRS[i]['integrated']
    assert obs['source']['W']==PAIRS[i]['slip']['stock']
    assert obs['source']['final']==w['final']['signed']==l['final']['signed']
    result=dict(seed=int(seed),original=l['status'],eligible=l['admission']['eligible'],
        reasons=l['admission']['reasons'],controlStatus=previous['status'],
        gameplayMapping='unapproved',verticalStrict='not_run')
    if not previous['strict']:
        assert not l['strict'] and l['decision']['verified']
        assert previous['decision']==l['decision'] and previous['decision']['phase2']=='not_run'
        result['decision']=l['decision']
        return result
    for folder in (t/'historical',t/'traced'):
        r=read(folder,'result')
        assert r['imported']==previous['imported'] and r['strict']
        assert read(folder,'evidence')==previous['evidence']
        assert read(folder,'maps')==read(d,'maps') and r['regional']==l['regional']
        n=read(folder,'natural')
        assert n['streams']==w['streams'] and n['axes']==w['axes']
    for k in ('phase','passes','result','evidence','natural'):
        rel=Path('causal-slip')/'i'/f'{seed}-{k}.json'
        assert (t/'historical'/rel).read_bytes()==(t/'traced'/rel).read_bytes()
    receipt=load(t/'published'/(seed+'-handoff.json'))
    assert receipt['checkpoint']==load(t/'published'/(seed+'-pin.json'))
    assert receipt['archive']==previous['imported']
    assert all(receipt['visits'][k]>=v['count']>0 for k,v in receipt['channels'].items())
    result['historicalReplay']=previous['evidence']['replayHash']
    result['channelDigests']={k:x['digest'] for k,x in receipt['channels'].items()}
    return result


if __name__=='__main__':
    d,t=map(Path,sys.argv[1:])
    print(json.dumps([audit(d,t,i) for i in range(4)],indent=1))
