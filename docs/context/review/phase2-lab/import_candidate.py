"""Cold strict import. The independent reference is regenerated from the requested root and version."""
from pathlib import Path
import argparse
import gzip
import json
import sys
import time
from tempfile import mkdtemp
from run_candidate import VERSION, execute, seed32, node, emit


def check_header(file,seed,version):
    if version!=VERSION:
        raise ValueError('unsupported generator version')
    prefix=f'{{"algorithm":"{version}","seed":{seed32(seed)},'.encode()
    with gzip.open(file,'rb') as raw:
        if raw.read(len(prefix))!=prefix:
            raise ValueError('expected seed or generator version differs')


def compare(file,canonical):
    # Bound incoming expansion by the independently generated content.
    with gzip.open(file,'rb') as supplied, gzip.open(canonical,'rb') as known:
        while True:
            ref=known.read(1<<20)
            if supplied.read(len(ref) if ref else 1)!=ref:
                raise ValueError('world is not an exact replay')
            if not ref:
                return


def restore(file,out,seed,version,*,handoff=False):
    start=time.monotonic()
    if out.exists():
        raise FileExistsError('refusing to replace previous local results')
    check_header(file,seed,version)
    out.parent.mkdir(parents=True,exist_ok=True)
    parent=Path(mkdtemp(dir=out.parent,prefix='import-'))
    generated=parent/'replay'
    try:
        status=execute(generated,seed,assess=handoff)
        if not status['exported']:
            raise ValueError('the requested physical root does not authorize an export')
        compare(file,generated/'world.json.gz')
        replay=time.monotonic()
        if handoff and not status['eligible']:
            raise ValueError('geography is ineligible for handoff')
        result=node('root_open',generated,file,str(seed),version,*([sys.executable] if handoff else []))
        if handoff:
            emit(generated/'view.json',result['view'])
        assert result['seed']==seed and result['algorithm']==version
        emit(generated/'import.json',result)
        emit(generated/'costImport.json',dict(replaySeconds=replay-start,
            verificationSeconds=time.monotonic()-replay))
        if out.exists():
            raise FileExistsError('target has changed')
        generated.rename(out)
    except Exception as error:
        # Keep the independent diagnostic source. Never publish or reuse an unchecked import.
        emit(parent/'failed.json',dict(seed=seed,version=version,error=type(error).__name__,reason=str(error)))
        raise
    parent.rmdir()
    return result


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('seed',type=int)
    parser.add_argument('file',type=Path)
    parser.add_argument('out',type=Path)
    parser.add_argument('--handoff',action='store_true',help='Recheck admission and produce a projection after strict replay')
    args=parser.parse_args()
    print(json.dumps(restore(args.file.resolve(),args.out.resolve(),args.seed,VERSION,handoff=args.handoff),allow_nan=False))
