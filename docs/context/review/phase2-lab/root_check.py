"""T1 component replay. Archived data are read only in this test and never selected by a new seed."""
import sys
from pathlib import Path
from root_source import ground,seed32
from root_weather import measure,MODE,Steps,Planet,read,fingerprint,emit

E=Path(__file__).parent/'evidence'
SOURCE=1541067307


def match(values,ref):
    for k,v in values.items():
        assert v==ref[k],k


def fixture(p,out,tmp,rock):
    # Isolate all generated artifacts from the frozen source.
    d=tmp/MODE
    d.mkdir(exist_ok=True)
    for k in ('','-chronology','-parts','-observations','-timing','-terrain','-atmosphere','-weather'):
        for ext in (['.json'] if k=='' else ['.json','.npz'] if k=='-chronology' else ['.npz']):
            path=out/MODE/f'{SOURCE}{k}{ext}'
            assert path.is_file()
            if not (d/path.name).exists():
                (d/path.name).symlink_to(path.resolve())
    steps=Steps()
    check=measure(p,tmp,rock,steps)
    emit(tmp/'climate.json',check)
    emit(tmp/'time.json',steps.elapsed)
    return check


def verify(tmp):
    rock=read(tmp/'solid.json')
    old=next(x for x in read(E/'ground.json') if x['seed']==SOURCE)
    match(rock,old)
    t=read(tmp/'climate.json')
    match(t['atmosphere'],read(E/'extended-air.json')[0])
    match(t['environment'],read(E/'extended-chain.json')[0])
    match(t['weather'],read(E/'extended-weather.json')[0]|{'i':SOURCE})
    print('verified',SOURCE,fingerprint(rock),fingerprint(t))


if __name__=='__main__':
    out,tmp=map(Path,sys.argv[1:])
    for s in [-1,2**32,1.,True,'12']:
        try:
            seed32(s)
        except ValueError:
            continue
        raise AssertionError('invalid root')
    for s in [0,2**32-1]:
        assert seed32(s)==s
    p=Planet()
    if not (tmp/'solid.json').exists():
        emit(tmp/'solid.json',ground(p,tmp,SOURCE))
    if not (tmp/'climate.json').exists():
        fixture(p,out,tmp,read(tmp/'solid.json'))
    verify(tmp)
