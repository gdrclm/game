"""Isolated Phase 2 candidate. One explicit seed and one new directory per run."""
from pathlib import Path
import sys
import os
import argparse
import time
import json
import resource

if not __debug__:
    raise RuntimeError('Assertions must be enabled for physical source verification')
if os.environ.get('OPENBLAS_NUM_THREADS') not in (None,'1'):
    raise RuntimeError('set OPENBLAS_NUM_THREADS=1 for deterministic generation')
os.environ['OPENBLAS_NUM_THREADS']='1'
HERE=Path(__file__).resolve().parent
sys.path[1:1]=[str(HERE.parent/t) for t in
    ('atlas5','atlas4','atlas3','atlas2','planetary','vertical-exchange','air-balance','procedural')]
from root_source import VERSION,ground,seed32,Planet
from root_weather import run as produce,Steps,emit
from root_network import context,node,Transport
from root_events import run as events
from physical_session import session
from root_weather import VERSION as AIR_VERSION,MODE


def physical(out,seed,steps):
    p=Planet()
    stone=steps.call('material',ground,p,out,seed32(seed))
    emit(out/'solid.json',stone)
    with session(p,out,seed,AIR_VERSION,MODE) as reader:
        result=downstream(p,out,stone,steps)
    print('physical session reads',reader.reads,file=sys.stderr,flush=True)
    return result


def downstream(p,out,stone,steps,weather=produce):
    air=weather(p,out,stone,steps)
    emit(out/'climate.json',air)
    records=steps.call('records',node,'root_records',out)
    emit(out/'records.json',records)
    state=steps.call('state',context,out,p,air,records)
    t=Transport(out,state,steps)
    t.geometry()
    t.cuts()
    t.delivery()
    t.areas()
    events(t)
    return t


def complete(job):
    seed=job.s.s
    for name,value in job.s.generated.items():
        if json.loads((job.out/(name+'.json')).read_text())!=value:
            raise ValueError('replaced source '+name)
    output=node('root_engine',job.out)
    emit(job.out/'engine.json',output)
    data=output['data']
    assert data['seed']==seed==data['i']
    return dict(version=VERSION,seed=seed,stage='phase2',status=data['status'],
                exported=data['exported'],problems=data['problems'],steps=list(job.s.generated))


def execute(out,seed):
    seed32(seed)
    out.mkdir(parents=True,exist_ok=False)
    started=time.monotonic()
    steps=Steps()
    def cost():
        return dict(version=VERSION,seed=seed,seconds=time.monotonic()-started,
            wall=steps.elapsed,maxRSSKiB=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
            maxChildRSSKiB=resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss)
    try:
        job=physical(out,seed,steps)
        status=steps.call('phase2',complete,job)
        print(json.dumps(status,allow_nan=False))
    finally:
        emit(out/'cost.json',cost())


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('seed',type=int)
    parser.add_argument('out',type=Path)
    args=parser.parse_args()
    execute(args.out.resolve(),args.seed)
