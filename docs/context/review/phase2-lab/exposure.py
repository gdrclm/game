"""Measured dry surfaces only. Keep the aquatic ledger intact and addressable."""
from pathlib import Path
from hashlib import sha256
import sys
import json
import numpy as np
from sphere import Planet
from roots import ALL,snapshot,read
from water_support import read_geometry,contact
from proof4 import fingerprint,unpack
from ledger5 import content

E=Path(__file__).parent/'evidence'


def measure(p,q,out,s):
    from roots import CONFIRMED
    previous=next(t for t in read(E/'intersections.json') if t['seed']==s)
    m,x,obs,w,clock=snapshot(p,q,s,tick=True)
    inputs,coord=read_geometry(q,s)
    folder=q/'access'/'cosine-1'
    a=unpack(folder/f'{s}.npz')
    receipt=read(folder/f'{s}.json')
    cert=CONFIRMED[s]
    assert fingerprint(receipt)==cert['access'] and receipt['fields']==content(a)
    return from_source(p,out,previous,cert,m,x,obs,clock,coord,a)


def from_source(p,out,previous,cert,m,x,obs,clock,coord,a):
    s=m['seed']
    assert previous['seed']==cert['seed']==s and cert['origin']==previous['origin']
    n=m['steps']
    land=x['z']>0
    idx=np.flatnonzero(land)
    pairs,group,count=np.unique(np.column_stack([coord[k][idx] for k in ('climate','drainage')]),
                                      axis=0,return_inverse=True,return_counts=True)
    group=group.ravel()
    assert len(pairs)==previous['pairs'] and count.sum()==previous['land']
    renewed=contact(p,land,clock,n,a)[:,idx]
    dry=a['dry'][:,idx]
    assert np.all((renewed<=dry)&(dry<=n))
    D,E1,inundated=[obs[k][8:,idx] for k in ('airDeficit','evap','inundated')]
    assert np.all((inundated==0)|(inundated==1))
    open_=inundated==0
    permanent=open_.all(0)
    assert np.all(dry[open_]==n)
    assert np.all((D>=E1)&(E1>=0))
    unmet=np.divide(D-E1,D,out=np.zeros_like(D),where=D>0)
    assert np.all((unmet>=0)&(unmet<=1))
    lack=np.maximum(0.,D-obs['rain'][8:,idx]-obs['melt'][8:,idx])
    deficit=np.divide(lack,D,out=np.zeros_like(D),where=D>0)
    def total(v):
        return np.stack([np.bincount(group,g) for g in v],axis=1)
    rows=[]
    for mask in (open_,np.broadcast_to(permanent,open_.shape)):
        vals=[total(mask*quantity) for quantity in (1,n-renewed,unmet,deficit)]
        rows.append(np.stack(vals,axis=2))
    table=[]
    for j,(b,d) in enumerate(pairs):
        table.append([f'band_{b}',f'drain_{d}',int(count[j]),*[v[j].tolist() for v in rows]])
    blob=json.dumps(dict(seed=s,origin=cert['origin'],support=previous['sha'],steps=n,table=table),
                    separators=(',',':'),allow_nan=False).encode()
    (out/f'{s}-exposure.json').write_bytes(blob)
    print(s,len(idx),int(permanent.sum()),int((~open_).all(0).sum()),file=sys.stderr,flush=True)
    return dict(seed=s,origin=cert['origin'],support=previous['sha'],sha=sha256(blob).hexdigest(),
                land=len(idx),permanent=int(permanent.sum()),allClosed=int((~open_).all(0).sum()),
                someOpen=int((open_.any(0)&~permanent).sum()),dryAmbiguous=int(((~open_)&(dry==n)).sum()),
                partlyWet=int(((dry>0)&(dry<n)).sum()),anyTimeDry=int((dry.sum(0)>0).sum()),
                lakeDeficit=float(np.sum(unmet*(dry==0))),lakePositive=int(((unmet>0)&(dry==0)).sum()))


if __name__=='__main__':
    q,out=map(Path,sys.argv[1:3])
    cases=tuple(map(int,sys.argv[3:])) or ALL
    p=Planet()
    print(json.dumps([measure(p,q,out,s) for s in cases],indent=1,allow_nan=False))
