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


class PhysicalRefusal(Exception):
    """Stop only at an affirmative physical measurement, before expensive dependent work."""


def physical(out,seed,steps,assess=False):
    p=Planet()
    stone=steps.call('material',ground,p,out,seed32(seed))
    emit(out/'solid.json',stone)
    measured=None
    if assess:
        from root_geography import material,limits
        measured=steps.call('support',material,p,out,stone)
        reasons=limits(measured[0])
        if reasons:
            emit(out/'geography.json',measured[0])
            raise PhysicalRefusal('material',reasons)
    with session(p,out,seed,AIR_VERSION,MODE) as reader:
        result=downstream(p,out,stone,steps,measured=measured)
    print('physical session reads',reader.reads,file=sys.stderr,flush=True)
    return result


def downstream(p,out,stone,steps,weather=produce,measured=None):
    air=weather(p,out,stone,steps)
    emit(out/'climate.json',air)
    records=steps.call('records',node,'root_records',out)
    emit(out/'records.json',records)
    state=steps.call('state',context,out,p,air,records)
    if measured is not None:
        from root_geography import shoreline
        frame=steps.call('geography',shoreline,state,measured)
        emit(out/'geography.json',frame)
        if not state.packet['groups']:
            if state.packet['archipelagoGeometry']:
                raise ValueError('incomplete geographic groups')
            raise PhysicalRefusal('geography',[dict(code='archipelago',actual=0,required=1,
                sources=['physicalCoastalTopology.islands','archipelagoRegions'])])
    t=Transport(out,state,steps)
    t.geometry()
    t.cuts()
    t.delivery()
    if measured is not None and not t.s.generated['cut-records']['fields']:
        raise PhysicalRefusal('transport',[dict(code='measured_maritime_chokepoint',actual=0,required=1,
            sources=['coastalAccessTopology','chokepoints.recordLinks'])])
    t.areas()
    events(t)
    return t


def complete(job,assess=False):
    seed=job.s.s
    for name,value in job.s.generated.items():
        if json.loads((job.out/(name+'.json')).read_text())!=value:
            raise ValueError('replaced source '+name)
    output=node('root_engine',job.out,*(['--assess'] if assess else []))
    emit(job.out/'engine.json',output)
    data=output['data']
    assert data['seed']==seed==data['i']
    result=dict(version=VERSION,seed=seed,stage='phase2',status=data['status'],
                exported=data['exported'],problems=data['problems'],steps=list(job.s.generated))
    if assess:
        attempt=json.loads((job.out/'assessment.json').read_text())
        result.update(assessment=attempt['status'],eligible=attempt['eligible'])
        if not data['exported'] and not attempt['verified']:
            raise ValueError('unclassified rejection, see assessment.json')
    return result


def execute(out,seed,*,assess=False,handoff=False):
    seed32(seed)
    out.mkdir(parents=True,exist_ok=False)
    started=time.monotonic()
    steps=Steps()
    def cost():
        return dict(version=VERSION,seed=seed,seconds=time.monotonic()-started,
            wall=steps.elapsed,maxRSSKiB=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
            maxChildRSSKiB=resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss)
    try:
        job=physical(out,seed,steps,assess or handoff)
        result=steps.call('phase2',complete,job,assess or handoff)
        if handoff and result['exported'] and result['eligible']:
            del job
            answer=steps.call('projection',node,'root_open',out,out/'world.json.gz',str(seed),VERSION,sys.executable)
            result['view']=answer['view']
            result['places']=answer['places']
            emit(out/'view.json',answer['view'])
        return result
    except PhysicalRefusal as error:
        stage,reasons=error.args
        status=dict(version=VERSION,seed=seed,stage=stage,status='geographic',eligible=False,
                    exported=False,phase2='not_run',reasons=reasons)
        emit(out/'assessment.json',status)
        return status
    finally:
        emit(out/'cost.json',cost())


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('seed',type=int)
    parser.add_argument('out',type=Path)
    parser.add_argument('--assess',action='store_true',help='Measure geographic suitability on the same input')
    parser.add_argument('--handoff',action='store_true',help='Assess and project only the verified admitted world')
    args=parser.parse_args()
    print(json.dumps(execute(args.out.resolve(),args.seed,assess=args.assess,handoff=args.handoff),allow_nan=False))
