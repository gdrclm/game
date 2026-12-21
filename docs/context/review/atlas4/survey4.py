"""Inventory a previously declared input. Never substitute a different world on failure."""
from pathlib import Path
import sys
import json
from settings import HERE, ROOTS, HOLDOUT
from proof4 import Planet, read, load, fingerprint, emit
from crust import generate
from kinship import support
import check_routes
import routes4
import sills


def verify(p,d,y,seed):
    base=y/'joint'
    pinned=read(base/f'{seed}-proof.json')['identity']
    m,x,_=load(p,y,seed,pinned=pinned)
    r=generate(p,d,seed)
    assert r.proof==m['geology'] and r.centres==m['centres']
    kin=support(p,r)
    if seed in ROOTS:
        ref=read(HERE/'evidence'/f'{seed}-identity.json')
        assert {k:v for k,v in ref.items() if k!='sensitivity'}==kin
        kin=ref
    emit(base/f'{seed}-identity.json',kin)
    sills.run(p,y,seed)
    routes4.run(p,y,seed)
    result=check_routes.run(p,y,seed)
    emit(base/f'{seed}-transport.json',result)
    return dict(seed=seed,identity=pinned,source=fingerprint(kin),
                land=len(kin['continents']),supported=sum(g['supported'] for g in kin['continents']),
                mountains=len(kin['mountains']),islands=len(kin['islands']),
                atLeastSeven=sum(i['cells']>=7 for i in kin['islands']),
                a=len(kin['A']),b=len(kin['B']),correctedA=sum(
                  a['distinguished'] and not a['rigidAlsoWet'] for a in kin['A']),
                localB=sum(b['localMerger'] and b['formerWater'] for b in kin['B']),
                transport=fingerprint(result))


if __name__=='__main__':
    d,y=map(Path,sys.argv[1:3])
    p=Planet()
    for key in sys.argv[3:]:
        report=verify(p,d,y,int(key))
        emit(y/'joint'/f'{key}-survey.json',report)
        print(json.dumps(report,allow_nan=False),flush=True)
