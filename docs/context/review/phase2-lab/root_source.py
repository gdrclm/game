"""Start from one strict uint32, without an ordinal, a reference surface or an eligibility test."""
import sys
import time
from pathlib import Path
from hashlib import sha256
import json
import numpy as np
from root_material import source
from solid_source import generate,physical
from ground import Planet,subset,read_solid
from kinship import support
from simulation import save,emit,inputs
from proof4 import fingerprint

VERSION='paths-phase2-sphere-lab-1'


def seed32(seed):
    if type(seed) is not int or not 0<=seed<=0xffffffff:
        raise ValueError('explicit uint32 seed required')
    return seed


def ground(p,out,seed):
    s=seed32(seed)
    raw=inputs(s)
    assert raw['seed']==s and len(raw['streams'])==14
    tag=out/'stone'/str(s)
    tag.parent.mkdir(exist_ok=True,parents=True)
    if tag.with_suffix('.json').exists():
        raise FileExistsError('refusing to replace existing physical history')
    root=generate(p,None,s,origin=source(p,s))
    m,x=physical(p,s,root)
    assert (m['streams']==raw['streams'] and m['profile']==raw['profileHash']
            and m['W']==raw['W'] and root.proof==m['geology'])
    kin=support(p,root)
    packet=subset(p,m,x,kin)
    blob=json.dumps(packet,allow_nan=False,separators=(',',':')).encode()
    save(tag.with_suffix('.npz'),**x)
    emit(tag.with_suffix('.json'),m)
    (out/f'{s}-ground.json').write_bytes(blob)
    emit(out/f'{s}-kinship.json',kin)
    static,observed=read_solid(out,s)
    assert static==m and observed.keys()==x.keys() and all(np.array_equal(a,observed[k]) for k,a in x.items())
    return dict(seed=s,origin=fingerprint(m),physical=m['physical'],kinship=packet['kinship'],
        source=packet['observed']['areaKeys'],sha=sha256(blob).hexdigest(),
        measured=dict(continents=len(kin['continents']),supported=sum(int(u['supported']) for u in kin['continents']),
            islands=len(kin['islands']),mountains=len(kin['mountains']),zones=len(m['centres']),
            A=len(kin['A']),B=len(kin['B']),sites=m['geology']['mantle']['active']))


def main():
    out=Path(sys.argv[1])
    s=int(sys.argv[2])
    t=time.monotonic()
    result=ground(Planet(),out,s)
    print(json.dumps(result,allow_nan=False,indent=1))
    print('ground',time.monotonic()-t,file=sys.stderr)


if __name__=='__main__':
    main()
