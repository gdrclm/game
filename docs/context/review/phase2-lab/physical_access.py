"""Rebuild the accessible reservoirs on a changed physical source, never reuse the old water clock."""
from pathlib import Path
import numpy as np
import sys
import json
from air_verify import Planet,read,verify,fingerprint,content,unpack
from background import E
from physical_session import checked
from reach5 import observe,decode,time_counts,SERIES
from fresh4 import measure
from simulation import save,emit

VERSION='lab-synchronous-water-1'


def states():
    m=read(E/'sill-2.json')
    return m['worlds']+[m['refined']]+read(E/'air-1.json')['worlds']


def bind(p,out,row):
    s=row['seed']
    m,x,o,w,fields,atlas,proof=checked(p,out,s,version=row['version'],mode=row['mode'])
    if (fingerprint(m)!=row['origin'] or fingerprint(proof)!=row['ledger'] or
        m['origin']!=row['surface'] or content(atlas)!=row['source'] or row['steps']!=m['steps']):
        raise ValueError('incompatible world or atmospheric receipt')
    return m,x,o,w,fields,atlas,proof


def rebuild(p,out,row):
    m,x,o,_,ledger,_,proof=bind(p,out,row)
    n=m['steps']
    dry=x['z']>0
    counts,distances,checks=observe(p,dry,ledger['tick'],n)
    assert np.array_equal(counts['newLocal']>0,ledger['warmDryRenewed']>0)
    assert np.array_equal(counts['movement']>0,ledger['warmDryOut']>0)
    old,_=measure(p,x,o,m)
    assert np.all(~np.isfinite(old['allDays'])|(counts['network']==n).all(0))
    store={**counts,**{k+'Km':v for k,v in distances.items()},
           'effectiveFraction':old['duty'],'legacyKm':old['seasonal'],
           'warmDryKgM2':ledger['warmDryOut'],'supportedKgM2':ledger['warmDryRenewed']}
    first=decode(ledger['tick'][::n])
    assert not first[:,5].any()
    moving=first[:,4]&~first[:,1]&dry
    time=time_counts(counts,moving,n)
    assert time['initialMoving']+time['laterMovingWithoutProof']==int((counts['movement']-counts['newLocal']).sum())
    receipt=dict(seed=m['seed'],mode=m['mode'],origin=fingerprint(m),clock=fingerprint(proof),
             fields=content(store),checks=checks,subnormal=proof['subnormal'],n=n,
             totalLand=int(dry.sum()),version=VERSION,**time)
    d=out/m['mode']/'bound'
    d.mkdir(exist_ok=True)
    save(str(d/f"{m['seed']}-access.npz"),**store)
    emit(d/f"{m['seed']}-access.json",receipt)
    print(m['seed'],m['mode'],checks,file=sys.stderr,flush=True)
    return receipt


def read_access(out,row,receipt):
    d=out/row['mode']/'bound'
    s=row['seed']
    store=unpack(d/f'{s}-access.npz')
    if not (receipt==read(d/f'{s}-access.json') and
        receipt['version']==VERSION and receipt['n']==row['steps'] and receipt['seed']==s and
        receipt['fields']==content(store) and receipt['origin']==row['origin'] and
        receipt['clock']==row['ledger']):
        raise ValueError('water ledger or attribution changed')
    return store


def contrast(out,items,receipts):
    assert len(items)==len(receipts)==5
    arrays=[read_access(out,r,b) for r,b in zip(items,receipts,strict=True)]
    results=[]
    for a,b in [(3,0),(4,1),(0,2)]:
        src,dest=items[a],items[b]
        assert src['surface']==dest['surface']
        channels={}
        for k in SERIES:
            days=[arrays[i][k].sum(0)*90./items[i]['steps'] for i in [a,b]]
            before,after=days
            err=abs(before-after)
            channels[k]=dict(meanAbsDays=float(err.sum()/receipts[a]['totalLand']),
                peakAbsDays=float(err.max()),changed=int((err>0).sum()),
                lost=int(((before>0)&(after==0)).sum()),gained=int(((before==0)&(after>0)).sum()),
                quarterLoss=int(((arrays[a][k]>0)&(arrays[b][k]==0)).sum()),
                quarterGain=int(((arrays[a][k]==0)&(arrays[b][k]>0)).sum()))
        results.append(dict(seed=src['seed'],first=src['origin'],second=dest['origin'],channels=channels))
    return dict(observed=receipts,differences=results)


if __name__=='__main__':
    out=Path(sys.argv[1])
    p=Planet()
    cases=states()
    if '--reuse' in sys.argv:
        rows=[read(out/r['mode']/'bound'/f"{r['seed']}-access.json") for r in cases]
    else:
        rows=[rebuild(p,out,row) for row in cases]
    print(json.dumps(contrast(out,cases,rows),indent=1,allow_nan=False))
