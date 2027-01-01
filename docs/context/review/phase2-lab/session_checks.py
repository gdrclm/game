"""Cold-to-warm parity at all physical stages. The template is a completed source run."""
import json
import sys
import time
import os
from pathlib import Path
from run_candidate import Planet,Steps,MODE,AIR_VERSION,session,downstream,emit
from root_weather import measure,read,fingerprint,content
from physical_session import sources,checked,_active


def reject(fn):
    try:
        fn()
    except ValueError:
        return
    raise AssertionError('unsafe atmosphere reuse')


def local(out,target):
    ref=read(out/'solid.json')
    seed=ref['seed']
    target.mkdir(exist_ok=False)
    for path in [*sources(out,seed,MODE),out/f'{seed}-ground.json',out/f'{seed}-kinship.json',out/'solid.json']:
        p=target/path.relative_to(out)
        p.parent.mkdir(parents=True,exist_ok=True)
        p.symlink_to(path.resolve())
    return ref


def test(p,tmp,seed):
    start=time.monotonic()
    get=lambda world=p,s=seed,mode=MODE,v=AIR_VERSION:checked(world,tmp,s,version=v,mode=mode)
    with session(p,tmp,seed,AIR_VERSION,MODE) as reader:
        frame,x,*rest=get()
        t=time.monotonic()
        old=frame['streams'].copy()
        frame['streams'].clear()
        reject(lambda:x['z'].__setitem__(0,0))
        reject(lambda:x['z'].setflags(write=True))
        x.clear()
        q=get()
        assert q[0]['streams']==old and 'z' in q[1]
        warm=time.monotonic()-t
        reject(lambda:get(s=seed^1))
        reject(lambda:get(v='other'))
        reject(lambda:get(mode='other'))
        reject(lambda:get(world=None))
        # Change only a private copy and restore both size and mtime.
        path=tmp/MODE/f'{seed}-chronology.json'
        prev=path.resolve()
        stat=path.stat()
        path.unlink()
        data=bytearray(prev.read_bytes())
        data[len(data)//2]^=1
        path.write_bytes(data)
        os.utime(path,ns=(stat.st_atime_ns,stat.st_mtime_ns))
        assert path.stat().st_size==stat.st_size and path.stat().st_mtime_ns==stat.st_mtime_ns
        reject(get)
        path.unlink()
        path.symlink_to(prev)
        again=get()
        assert q[0]==again[0] and q[-1]==again[-1]
        assert [content(d) for d in q[1:-1]]==[content(d) for d in again[1:-1]]
        assert reader.reads==3
    assert _active.get() is None and reader.verified is None
    return dict(cold=t-start,warm=warm,negative=['write','writable','seed','version','mode','planet','sameSizeAndTime'],
        independent=['metadata','keys'],restored=True,released=True)


def checks(out,target):
    ref=local(out,target)
    p=Planet()
    s=ref['seed']
    result=test(p,target,s)
    steps=Steps()
    with session(p,target,s,AIR_VERSION,MODE) as reader:
        job=downstream(p,target,ref,steps,measure)
    compare={}
    for k in ['solid','climate','records',*job.s.generated]:
        a=read(out/(k+'.json'))
        observed=read(target/(k+'.json'))
        assert a==observed,k
        compare[k]=fingerprint(a)
    report=dict(seed=s,controls=result,reads=reader.reads,verified=compare,wall=steps.elapsed)
    emit(target/'session-cost.json',report)
    print(json.dumps(report,indent=1,allow_nan=False))


if __name__=='__main__':
    checks(*map(Path,sys.argv[1:]))
