"""Frozen coupled-column transfer. The historical Atlas-5 generator is never invoked."""
from pathlib import Path
import numpy as np
import sys
import json
from marine_verify import (verify,VERSION,corruption,content,unpack,fingerprint,policy,groups,opened,read,E,
                           evaluate,training,inspect_fields,Planet)
from marine_effect import witness,law,moments

MODE='coupled-2-16-1-ticks'
COHORT=(1541067307,2027109451)


def trace(p,out,ref,s):
    m,x,o,_,f,a,proof=verify(p,out,s,version=VERSION,mode=MODE)
    seal=next(k for k in read(E/'ground.json') if k['seed']==s)
    assert seal['origin']==m['origin'] and len(m['streams'])==14
    assert m['forcing']['exchange']==policy('coupled')
    assert m['saturationTransfer']['attempts']==m['transport']['ascents']
    assert m['saturationTransfer']['peakFraction']<=m['flow']['faceBound']+1e-12
    parts=unpack(out/MODE/f'{s}-parts.npz')
    assert m['columnFields']==content(parts)
    tests=corruption(m,parts,a)
    stores=m['seasons'][-1]['stocks']
    assert len(stores)==9 and min(stores.values())>=0.
    product=dict(seed=s,origin=fingerprint(m),surface=m['origin'],ledger=fingerprint(proof),
        version=m['version'],mode=MODE,steps=m['steps'],source=content(a),
        current=evaluate(o,x),years=m['years'],ascents=m['transport']['ascents'],cfl=m['flow']['maxCFL'],
        total=max(d['worst'] for d in m['seasons']),
        phases=max(abs(v) for d in m['seasons'] for v in d['balances'].values()),
        carrier=max(m['transport']['balance']),clock=content(f),flux=m['flow']['flux'],carrierKey=m['flow']['carrier'],
        relation=policy('coupled'),parts=m['columnFields'],endStocks=stores,
        audit=m['saturationTransfer'],faceBound=m['flow']['faceBound'],negatives=tests,
        activity=m['activityClock'],profile=groups(x,parts,opened(f['tick'],m['steps'])/m['steps']))
    product['vapour']=inspect_fields(p,ref,product,m,x,o,f,a)
    print('verified',s,product['current']['mean'],product['current']['peak'],product['current']['annualSnowChange'],
          product['total'],product['phases'],flush=True,file=sys.stderr)
    return product


def assess(out,cohort):
    p=Planet()
    ref=training(out)
    rows=[trace(p,out,ref,s) for s in cohort]
    t=law(out)
    h,_=moments(out,t)
    for row in rows:
        result=witness(out,p,t,h,row)
        row['weather']=result['info']
        print('wind',row['seed'],row['weather']['sea']['meanPeak'],flush=True,file=sys.stderr)
        del result
    return rows


if __name__=='__main__':
    print(json.dumps(assess(Path(sys.argv[1]),COHORT),allow_nan=False,indent=1))
