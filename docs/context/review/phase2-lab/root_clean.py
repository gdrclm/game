"""Stage a standalone copy to test the real entry points without access to archived worlds."""
from hashlib import sha256
from pathlib import Path
import json
import subprocess
import sys

HERE=Path(__file__).resolve().parent
REPO=HERE.parents[3]
REVIEW=HERE.parent.relative_to(REPO)
LAB=HERE.relative_to(REPO)
CODE='air-balance atlas2 atlas3 atlas4 atlas5 bodies phase2-lab planetary procedural vertical-exchange water-cycle'
SOURCES={REVIEW/k for k in CODE.split()}
ASSETS={REVIEW/k for k in ('atlas4/modules.json','earth/ledger.json','water-cycle/profiles.json')}
# These are provenance, validation and coefficients from observed atmospheric data.
# They contain no Paths test seeds, generated records or prior simulation responses.
ASSETS.update(LAB/'evidence'/(k+'.json') for k in (
    'profile-marine','profile-surface','profile-test-2016','arco-profiles-2016',
    'wind-law','wind-parent','wind-moments','wind-material','synoptic-cov'))
ASSETS.update(LAB/'calibration'/k for k in (
    'wind-material.npz','wind-parent.npz','wind-law.npz','wind-moments.npz',
    'quiet-columns.json','quiet-columns.npz'))


def collect():
    root=Path('js/worldgen')
    names=subprocess.check_output(['git','ls-files','-z','--',root,*sorted(SOURCES),*sorted(ASSETS)],cwd=REPO)
    for k in sorted(Path(s) for s in names.decode().split('\0') if s):
        if k in ASSETS or (k.parent in SOURCES and k.suffix in ('.py','.c','.cpp','.cjs')) or (
                k.is_relative_to(root) and k.suffix=='.js'):
            if (REPO/k).is_symlink() or ('evidence' in k.parts and k not in ASSETS):
                raise ValueError(f'not a source file: {k}')
            yield k


def stage(destination):
    destination.mkdir(parents=True,exist_ok=False)
    digests={}
    for k in collect():
        target=destination/k
        target.parent.mkdir(parents=True,exist_ok=True)
        data=(REPO/k).read_bytes()
        target.write_bytes(data)
        digests[k]=sha256(data).hexdigest()
    missing=ASSETS-digests.keys()
    if missing:
        raise ValueError(f'missing calibration: {sorted(missing)}')
    seal=sha256(json.dumps({str(k):v for k,v in digests.items()},sort_keys=True).encode()).hexdigest()
    return dict(count=len(digests),digest=seal,inputs={str(k):digests[k] for k in sorted(ASSETS)})


if __name__=='__main__':
    print(json.dumps(stage(Path(sys.argv[1]).resolve()),indent=1))
