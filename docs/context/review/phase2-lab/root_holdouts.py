"""Register T4 roots before inspecting any geography. Never imported by the generator."""
from pathlib import Path
import gzip
import json
from hashlib import sha256

HERE=Path(__file__).resolve().parent
SALT='Paths/Phase2/SphereLab/Independent-1/'
LEGACY='paths:phase2:spherical-source-2:holdout:'


def word(label):
    return int.from_bytes(sha256(label.encode()).digest()[:4],'big')


def cohort():
    def historical(name):
        with gzip.open(HERE.parent/'mainland'/(name+'.jsonl.gz'),'rt') as f:
            yield from map(json.loads,f)
    first={r['seed'] for r in historical('measurements')}
    assert len(first)==429
    old=first|{a['seed'] for row in historical('searches') for a in row['attempts']}
    pinned=[word(LEGACY+str(k)) for k in range(4)]
    assert pinned==[947044805,3521849061,2520507504,813749187]
    controls=[2027808484,1168653571,1541067307,2027109451]
    prior=[1383485514,2221710166,2652135416,32621092,1374922973,1529702797]
    extreme=[0,1,2,2147483647,2147483648,4294967294,4294967295]
    old.update(controls+prior+extreme+pinned[:2])
    sample=[((4*(j%16)+j//16)<<26)+(word(SALT+str(j))%2**26) for j in range(64)]
    assert len(set(sample+pinned[2:]))==66
    assert set(sample+pinned[2:]).isdisjoint(old)
    assert sorted(x>>26 for x in sample)==list(range(64))
    assert [x>>28 for x in sample[:16]]==list(range(16))
    return dict(control=controls,additional=prior,edges=extreme,geologyOnly=pinned[:2],
        reserved=pinned[2:],namespace=SALT,priorFirst=len(first),priorExclusion=len(old),
        independent=sample[:16],extension=sample[16:])


if __name__=='__main__':
    print(json.dumps(cohort(),indent=1,allow_nan=False))
