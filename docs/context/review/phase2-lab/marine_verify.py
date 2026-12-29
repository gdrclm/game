"""Physical controls on unchanged signed geology and dry currents. Targeted marine interventions."""
from copy import deepcopy
from pathlib import Path
import numpy as np
import sys
import json
from air_verify import evaluate,verify,fingerprint,content,rollback,read,unpack
from physical_access import E,Planet,states
from marine_column import VERSION,PARTS,policy,check
from humidity_support import training,inspect_fields
from background import opened

RUNS=((0,'coupled',1),(1,'coupled',1),(0,'partition',1),(0,'contact',1),(0,'coupled',2))


def trial(key):
    k,arm,n=RUNS[key]
    return states()[k],arm,n,f'{arm}-2-16-{n}-ticks'


def change(obs,other):
    resp={}
    for k in ('precip','rain','snowfall','melt','sublimation','evap','airDeficit','runoff','terminal','convective','availableEnergy'):
        a,b=[r[k][8:].sum(0) for r in (obs,other)]
        assert np.isfinite(a+b).all()
        delta=b-a
        avg=float(a.mean())
        resp[k]=dict(before=avg,after=float(b.mean()),meanAbsolute=float(abs(delta).mean()),
            relativeL1=float(abs(delta).sum()/a.sum()) if avg>0 else None,positive=int((b>a).sum()),
            negative=int((b<a).sum()),maximum=float(abs(delta).max()),worst=int(abs(delta).argmax()))
    return resp


def corruption(m,parts,atm):
    negatives=[]
    for name in ('version','mode','arm','marine','test','clock','missing','reorder','total','capacity','source'):
        q=deepcopy(m)
        fields=parts.copy()
        inputs=atm.copy()
        if name=='version':
            q['version']='unrelated'
        elif name=='mode':
            q['mode']='sill-2-16-1'
        elif name in ('arm','test','marine'):
            q['forcing']['exchange'][name]='bad'
        elif name=='clock':
            fields['lowerCapacity']=np.roll(fields['lowerCapacity'],1,axis=0)
        elif name=='missing':
            fields.pop('upperVapour')
        elif name=='reorder':
            fields['upperCapacity'],fields['lowerCapacity']=fields['lowerCapacity'],fields['upperCapacity']
        elif name in ('capacity','total'):
            key='capacityKgM2' if name=='capacity' else 'vapourKgM2'
            inputs[key]=inputs[key].copy()
            inputs[key][0,0,0]+=1.
        else:
            q['columnFields']='incompatible'
        try:
            check(q,fields,inputs)
        except ValueError:
            negatives.append(name)
        else:
            raise RuntimeError('accepted invalid '+name)
    return negatives


def groups(x,parts,wet):
    lower,upper,L,H=[parts[k] for k in PARTS]
    def metrics(weight):
        amount=weight.sum()
        assert amount>0
        def avg(v):
            return float(np.sum(v*weight)/amount)
        return dict(lower=avg(lower/L),upper=avg(upper/H),overall=avg((lower+upper)/(L+H)),
                    lowKg=avg(lower),highKg=avg(upper),lowCap=avg(L),highCap=avg(H),
                    nearFullBottom=avg(lower/L>=1.-1.e-12),full=avg((lower+upper)/(L+H)>=1.-1.e-12),
                    lowerGreater=avg(lower/L>upper/H))
    dry=x['z']>0
    return dict(sea=metrics(np.broadcast_to(~dry,wet.shape)),land=metrics(np.broadcast_to(dry,wet.shape)),
                liquid=metrics(wet),closed=metrics((~dry)-wet))


def run(out,key,p,ref):
    row,arm,n,mode=trial(key)
    s=row['seed']
    baseline=states()[2] if n==2 else row
    root=out/mode
    target=root/f'{s}'
    m,x,o,w,f,a,proof=verify(p,out,s,version=VERSION,mode=mode)
    old=out/baseline['mode']/str(s)
    r=read(old.with_suffix('.json'))
    assert fingerprint(r)==baseline['origin'] and r['origin']==row['surface']==m['origin']
    assert all(r[k]==m[k] for k in ('seed','mesh','profile','W','streams','geology','centres','origin','levels',
                     'regional','staticHash','support','flow','windows','steps','snowExchange','heatAccumulator'))
    assert len(m['streams'])==14
    assert all(r['forcing'][k]==m['forcing'][k] for k in r['forcing'] if k!='version')
    assert m['forcing']['exchange']==policy(arm)
    assert m['steps']==n*row['steps'] and m['transport']['ascents']==n*row['ascents']
    assert m['seasons'][0]['start']==r['seasons'][0]['start']
    assert m['saturationTransfer']['attempts']==m['transport']['ascents']
    assert m['saturationTransfer']['peakFraction']<=m['flow']['faceBound']+1e-12
    before=unpack(str(old)+'-observations.npz')
    assert evaluate(before,x)==baseline['current']
    assert all(np.array_equal(before[k],o[k]) for k in ('windSpeed','temperature'))
    prior=unpack(str(old)+'-atmosphere.npz')
    assert content(prior)==baseline['source']
    assert all(np.array_equal(prior[k],a[k]) for k in a if k!='vapourKgM2')
    assert not np.array_equal(prior['vapourKgM2'],a['vapourKgM2'])
    parts=unpack(str(target)+'-parts.npz')
    assert m['columnFields']==content(parts)
    tests=corruption(m,parts,a)
    stores=m['seasons'][-1]['stocks']
    assert len(stores)==9 and min(stores.values())>=0.
    product=dict(seed=s,origin=fingerprint(m),surface=m['origin'],ledger=fingerprint(proof),
        reference=row['reference'],version=m['version'],mode=mode,steps=m['steps'],source=content(a),
        current=evaluate(o,x),years=m['years'],ascents=m['transport']['ascents'],cfl=m['flow']['maxCFL'],
        total=max(d['worst'] for d in m['seasons']),
        phases=max(abs(v) for d in m['seasons'] for v in d['balances'].values()),
        carrier=max(m['transport']['balance']),clock=content(f),flux=m['flow']['flux'],carrierKey=m['flow']['carrier'],
        relation=policy(arm),parts=m['columnFields'],before=baseline['origin'],endStocks=stores,
        audit=m['saturationTransfer'],faceBound=m['flow']['faceBound'],negatives=tests,
        response=change(before,o),activity=m['activityClock'],profile=groups(x,parts,opened(f['tick'],m['steps'])/m['steps']))
    product['vapour']=inspect_fields(p,ref,product,m,x,o,f,a)
    print('verified',s,mode,product['current']['mean'],product['current']['peak'],product['current']['annualSnowChange'],
          product['total'],product['phases'],flush=True,file=sys.stderr)
    return product


def repeat(out):
    base,_,_,mode=trial(0)
    s=base['seed']
    folder='coupled-replay'
    trace=rollback(out,s,mode,folder)
    a,b=[unpack(out/k/f'{s}-parts.npz') for k in (mode,folder)]
    assert set(a)==set(b)==set(PARTS) and all(np.array_equal(a[k],b[k]) for k in PARTS)
    trace['keys']['parts']=content(a)
    return trace


if __name__=='__main__':
    out=Path(sys.argv[1])
    ids=[int(k) for k in sys.argv[2:]] or list(range(len(RUNS)))
    if ids==[-1]:
        result=repeat(out)
    else:
        p=Planet()
        ref=training(out)
        result=[run(out,k,p,ref) for k in ids]
    print(json.dumps(result,indent=1,allow_nan=False))
