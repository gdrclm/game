"""G5/G8. Exercise the evidence checker on actual output pairs without changing them."""
from copy import deepcopy
from pathlib import Path
import sys
import tempfile
from root_import_receipt import read,delivery


def audit(first,cold):
    result=read(cold/'import.json')
    expected=delivery(first,cold,result)
    handoff='view' in result
    assert len(expected)==9+int(handoff)
    rejected=[]

    def reject(k,op,*args):
        try:
            op(*args)
        except (AssertionError,ValueError,FileNotFoundError):
            rejected.append(k)
            return
        raise AssertionError('unnoticed '+k)

    with tempfile.TemporaryDirectory() as test:
        folder=Path(test)
        # Reproduce the complete top-level set used by this reader.
        for f in cold.iterdir():
            if f.is_file():
                (folder/f.name).symlink_to(f.resolve())
        assert delivery(first,folder,result)==expected
        reject('same folder',delivery,cold,cold,result)
        for k in ('view','places'):
            bad=deepcopy(result)
            if handoff:
                del bad[k]
            else:
                bad[k]={}
            reject(k+' receipt',delivery,first,folder,bad)
        extra=folder/'unknown.gz'
        extra.symlink_to((cold/'world.json.gz').resolve())
        reject('extra archive',delivery,first,folder,result)
        extra.unlink()
        for name in sorted(expected):
            f=folder/name
            f.rename(extra)
            reject('renamed '+name,delivery,first,folder,result)
            extra.rename(f)
        if handoff:
            for name in ('places.json','view.json','view.json.gz'):
                f=folder/name
                f.unlink()
                reject('missing '+name,delivery,first,folder,result)
                f.symlink_to((cold/name).resolve())
            f=folder/'places.json'
            data=bytearray(f.read_bytes())
            data[-1]^=1
            f.unlink()
            f.write_bytes(data)
            reject('same size place edit',delivery,first,folder,result)
            f.unlink()
            f.symlink_to((cold/'places.json').resolve())
        assert delivery(first,folder,result)==expected
    return dict(seed=result['seed'],handoff=handoff,archives=expected,rejected=rejected,restored=True)


if __name__=='__main__':
    import json
    print(json.dumps(audit(*map(Path,sys.argv[1:])),indent=1,allow_nan=False))
