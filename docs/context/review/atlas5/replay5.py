"""Generate all original outputs with a passive final-year observer."""
from pathlib import Path
import sys
import json
from lab5 import VERSION
from run5 import run,label,Planet
from ledger5 import Ledger,confirm
from proof4 import fingerprint,read,unpack
from verify5 import FILES


def receipt(tag,m,o,w,pinned=None):
    info=read(str(tag)+'-chronology.json')
    if pinned is not None and pinned!=fingerprint(info):
        raise ValueError('recorded hash mismatch')
    values=unpack(str(tag)+'-chronology.npz')
    confirm(info,values,m,o,w)
    return info,values


def replay(p,d,q,s,method='cosine',refine=1,*,prior=True):
    stage=label(method,refine)
    target=q/'repeat'/stage if prior else q/stage
    physical=run(p,d,target,s,method,refine,observer=Ledger())
    if prior:
        for ext in FILES:
            name=f'{s}{ext}'
            if (target/name).read_bytes()!=(q/stage/name).read_bytes():
                raise ValueError('passive observation changed '+name)
    observations=unpack(target/f'{s}-observations.npz')
    timeline=unpack(target/f'{s}-timing.npz')
    info,_=receipt(target/str(s),physical,observations,timeline)
    print('ledger',s,info['source'],fingerprint(info),'matched',len(FILES) if prior else 0,flush=True)
    return info


if __name__=='__main__':
    d,q=map(Path,sys.argv[1:3])
    prior={'repeat':True,'fresh':False}[sys.argv[3]]
    method=sys.argv[4]
    refine=int(sys.argv[5])
    seeds=list(map(int,sys.argv[6:]))
    if not seeds or len(set(seeds))!=len(seeds):
        raise ValueError('distinct roots')
    p=Planet()
    for s in seeds:
        replay(p,d,q,s,method,refine,prior=prior)
