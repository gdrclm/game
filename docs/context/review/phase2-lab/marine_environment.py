"""Rebuild affected owners from the marine trial through environmental domains and shore profiles."""
from pathlib import Path
import json
import sys
import time
from physical_access import E,read,Planet,rebuild as measure
from environment_join import rebuild
from environment_scope import run
from environment_shores import scan as ports
from coast_clock import scan as front
from coast_outlets import scan as drainage
from coast_physics import scan as profile
from marine_effect import identity
from marine_seal import authenticate
from proof4 import fingerprint
from simulation import emit


def advance(out,p,row,key,stop=None):
    identity(row,key)
    return cascade(out,p,row,key,stop,authenticate)


def cascade(out,p,row,key,stop,check):
    args=dict(seed=row['seed'],origin=row['origin'],mode=row['mode'],trial=key)
    started=time.perf_counter()
    base=out/row['mode']/'bound'
    base.mkdir(exist_ok=True)
    tag=base/(str(row['seed'])+'-chain.json')
    before=read(tag) if tag.is_file() else {}
    if tag.is_file():
        check(out,p,before,row,key)
    def step(name,f,*params):
        if name in before:
            obj=before[name]
            assert obj['origin']==row['origin'] and obj['seed']==row['seed']
        else:
            obj=json.loads(json.dumps(f(*params),allow_nan=False))
            print(row['seed'],row['mode'],name,round(time.perf_counter()-started,1),file=sys.stderr,flush=True)
        args[name]=obj
        if name not in before:
            temporary=tag.with_suffix(".tmp")
            emit(temporary,args)
            temporary.replace(tag)
        return obj
    a=step('access',measure,p,out,row)
    e=step('environment',rebuild,p,out,row,a)
    step('scope',run,p,out,row,a,e)
    if stop=='land':
        return args
    r=step('shores',ports,p,out,row,e)
    c=step('front',lambda *t:front(*t)[0],out,p,r,e)
    d=step('mouth',drainage,out,p,row,e,r)
    step('physics',profile,out,p,row,e,r,c,d)
    assert read(tag)==args
    print('chain',row['seed'],fingerprint(args),file=sys.stderr,flush=True)
    return args


if __name__=='__main__':
    out=Path(sys.argv[1])
    select=sys.argv[2]
    items=read(Path(select) if select!='--fixed' else E/'marine-column.json')
    p=Planet()
    print(json.dumps([advance(out,p,items[k],k) for k in map(int,sys.argv[3:])],indent=1,allow_nan=False))
