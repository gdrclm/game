"""Independent receipts at the geometry/strategy boundary. No selection by route role."""
from pathlib import Path
import numpy as np
import sys,json
from route_state import load,Planet,E,read,PRIMARY,content,received
from environment_join import put
from sphere import R
from base64 import b64encode

VERSION='lab-spherical-route-source-1'


def dense(s):
    t=s.t
    origin=s.meta
    # Intern identical activity histories. Address order and bit order are schema fields.
    ar=np.packbits(s.calendar.T,axis=1,bitorder='little')
    # Lexicographic byte comparison, avoiding hundreds of per-byte field comparators.
    flat=np.ascontiguousarray(ar).view('V'+str(ar.shape[1])).ravel()
    values,idx=np.unique(flat,return_inverse=True)
    bank=values.view(np.uint8).reshape(-1,ar.shape[1])
    assert np.array_equal(bank[idx.ravel()],ar)
    assert np.array_equal(np.unpackbits(ar,axis=1,bitorder='little',count=len(s.calendar)).T,s.calendar)
    keys=t.portToken
    assert (keys>=0).all() and len(np.unique(keys,axis=0))==len(keys)
    assert np.array_equal(keys//64,s.coast['contacts'][s.coast['link'],:2])
    af=next(v for v in read(E/'approach-loss.json') if v['i']==origin['i'])
    w=received(s.base,s.s,'lanes',af['sha'])
    assert w['mesh']==s.mesh and w['origin']==origin['origin']
    assert np.array_equal(w['fine'],np.bincount(t.parent)==64)
    assert np.array_equal(w['season'],s.seasonality)
    data=dict(version=VERSION,i=origin['i'],seed=s.s,origin=origin['origin'],calendar=origin['active'],
              chronology=origin['clock'],bank=origin['bank'],weather=origin['channels'],lanes=af['sha'],
              coordinates=origin['coordinates'],mesh=s.mesh,unitsKm=R/1000.,ticks=len(s.calendar))
    book=dict(**data,codes=idx.ravel().tolist(),pages=[b64encode(x.tobytes()).decode('ascii') for x in bank],
              landings=np.column_stack([keys,s.coast['link'],s.slots]).tolist())
    sha=put(s.base/f'{s.s}-cells.json',book)
    print(s.s,len(bank),len(keys),file=sys.stderr,flush=True)
    return dict(**data,pages=len(bank),n=len(keys),sha=sha)


if __name__=='__main__':
    root=Path(sys.argv[1])
    p=Planet()
    cases=list(map(int,sys.argv[2:])) or PRIMARY
    print(json.dumps([dense(load(root,p,j)) for j in cases],indent=1,allow_nan=False))
