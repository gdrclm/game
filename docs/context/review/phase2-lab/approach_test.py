"""Independent refusal on corrupted, missing or relabelled measured access. No rerun."""
from pathlib import Path
from tempfile import TemporaryDirectory
import json
import sys
import numpy as np
from approach import trials
from approach_verify import inspect,row
from roots import ALL,read,fingerprint
from proof4 import unpack


def check(q,out):
    tests=trials()
    first=ALL[0]
    with TemporaryDirectory() as work:
        root=Path(work)
        def file(tag):
            return root/f'{first}-{tag}.json'
        for tag in ('local','access','contacts'):
            item=file(tag)
            item.write_bytes((out/item.name).read_bytes())
        raw=root/f'{first}-access.npz'
        raw.write_bytes((out/raw.name).read_bytes())
        base=inspect(q,root,first)
        assert base==row('destinations',first)
        failed=[]
        def refuse(key):
            try:
                inspect(q,root,first)
            except ValueError:
                failed.append(key)
                return
            raise AssertionError('accepted '+key)
        for tag,field in [('access','ledger'),('local','groups'),('contacts','origin'),('access','seconds')]:
            path=file(tag)
            before=path.read_bytes()
            info=json.loads(before)
            info[field]=None
            path.write_text(json.dumps(info))
            refuse(field)
            path.write_bytes(before)
        saved=raw.read_bytes()
        for name in ('signals','contacts','link','root'):
            arrays=unpack(raw)
            arrays[name].flat[0]^=1
            np.savez_compressed(raw,**arrays)
            refuse(name)
            raw.write_bytes(saved)
        assert base==inspect(q,root,first)
    assert len(failed)==8
    return dict(lab=tests,seed=first,negative=failed,restored=fingerprint(base))


if __name__=='__main__':
    print(json.dumps(check(*map(Path,sys.argv[1:3])),indent=1,allow_nan=False))
