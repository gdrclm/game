"""Compatibility and isolation checks. Only the test can open historical case tables."""
from pathlib import Path
import gzip
import json
import sys
import subprocess
from hashlib import sha256
from root_clean import ASSETS,REPO,LAB

seen=set()


def audit(event,args):
    if event=='open' and type(args[0]) is str and '/review/' in args[0]:
        path=Path(args[0]).resolve()
        if path.suffix in ('.npz','.json') and path.is_relative_to(REPO):
            seen.add(path.relative_to(REPO))


def controls():
    sys.addaudithook(audit)
    import run_candidate
    import roots,join5,geology,pin,worlds,precursor,water_support
    original=sorted(map(str,seen))
    assert seen<=ASSETS
    for module,keys in ((roots,['CONFIRMED']),(join5,['REPEATS']),(geology,['KEYS','PINS','LINEAGE']),
                        (worlds,['PAIRS']),(precursor,['KEYS']),(pin,['PAIRS'])):
        assert not set(keys).intersection(vars(module))
        for key in keys:
            first=getattr(module,key)
            assert first and first is getattr(module,key)
    assert pin.PAIRS is worlds.PAIRS and geology.KEYS==precursor.KEYS
    assert set(roots.CONFIRMED)==set(roots.ALL)==set(water_support.archived_phase2())
    assert all(c['id']==roots.CONFIRMED[s]['origin'] for s,c in join5.REPEATS.items())
    test=r"""
        const assert=require('node:assert/strict');
        const lab=k=>require('./'+k+'.cjs');
        const opened=()=>Object.keys(require.cache).filter(k=>k.includes('/evidence/')).length;
        lab('root_engine');
        assert.equal(opened(),0);
        const env=lab('environment_records'),w=lab('weather_read');
        const n=[env.items,env.scopes,w.seals,w.receipt,lab('opportunity').measures,lab('bearing_cost').seals];
        assert(n.every(items=>Array.isArray(items)&&items.length));
        assert.equal(w.seals,w.seals);
        assert.equal(w.receipt,w.receipt);
        console.log(JSON.stringify({initial:0,explicit:opened(),sizes:n.map(v=>v.length)}));
    """
    js=json.loads(subprocess.check_output(['node','-e',test],cwd=REPO/LAB))
    return dict(pythonInputs=original,explicitOnly=sorted(map(str,seen-ASSETS)),preserved=len(roots.ALL),node=js)


def parity(a,b):
    def read(path):
        return json.loads(path.read_bytes())
    summary={}
    for name in ['world','engine','strategy','admission','assessment']:
        first,second=[read(root/(name+'.json')) for root in (a,b)]
        assert first==second,name
        summary[name]=sha256(json.dumps(first,sort_keys=True,allow_nan=False).encode()).hexdigest()
    outputs={}
    for path in sorted(a.glob('*.gz')):
        h=sha256()
        with gzip.open(path) as old,gzip.open(b/path.name) as new:
            while True:
                left=old.read(1<<20)
                assert left==new.read(1<<20),path.name
                if not left:
                    break
                h.update(left)
        outputs[path.name]=h.hexdigest()
    stamp=read(b/'world.json')
    assert len(outputs)==9 and stamp['sha256']==outputs['world.json.gz']
    assert read(b/'assessment.json')['status']=='accepted'
    return dict(seed=stamp['seed'],metadata=summary,raw=outputs)


if __name__=='__main__':
    data=controls()
    if len(sys.argv)>1:
        data['parity']=parity(*map(Path,sys.argv[1:]))
    print(json.dumps(data,indent=1))
