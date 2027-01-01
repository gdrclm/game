"""Build the exact replay evidence for two independent worlds of the same version."""
from pathlib import Path
import gzip
import json
import hashlib
import sys
from root_import_tests import validate
from run_candidate import node


def receipt(first,cold):
    assert first.resolve()!=cold.resolve()
    def read(f):
        return json.loads(f.read_bytes())
    stamp=read(first/'world.json')
    assert stamp==read(cold/'world.json')
    result=read(cold/'import.json')
    assert all(result[k]==v for k,v in stamp.items())
    files={}
    for path in sorted(first.glob('*.gz')):
        with gzip.open(path) as a,gzip.open(cold/path.name) as b:
            h=hashlib.sha256()
            while True:
                block=a.read(1<<20)
                assert block==b.read(1<<20)
                if not block:
                    break
                h.update(block)
        files[path.name]=h.hexdigest()
    assert len(files)==9 and files[stamp['file']]==stamp['sha256']
    for name in ('engine','strategy'):
        assert read(first/(name+'.json'))==read(cold/(name+'.json'))
    engine=read(cold/'engine.json')
    assert engine['data']['status']=='pass' and engine['data']['exported']
    assert engine['data']['validationSignature']==result['report']
    assert result['packet']==engine['data']['packet']
    return dict(imported=result,uncompressed=files,engineAndStrategyEqual=True,
        tests=validate(first,cold),wire=node('root_wire_tests',first,cold),
        pipeline=read(cold/'cost.json'),engine=read(cold/'costEngine.json'),restore=read(cold/'costImport.json'))


if __name__=='__main__':
    print(json.dumps(receipt(*map(Path,sys.argv[1:])),indent=1,allow_nan=False))
