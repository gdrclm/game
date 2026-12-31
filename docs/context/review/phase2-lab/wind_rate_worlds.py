"""Conditional timing and the existing sampled series. No new physical or weather history."""
import sys,json
from math import fsum
import numpy as np
from pathlib import Path
from wind_sphere import source, PRIMARY, Planet
from wind_rates import evaluate, get, LEVELS, YEAR, ANNUAL, content, VERSION
from wind_material import save, unpack
from wind_addresses import load, confidence, N, SETS


def measure(mask,expected,other,obs):
    actual, forecast, independent = obs['starts'],expected['starts'],other['starts']
    total = lambda x: float(x[mask].sum(dtype=np.float64))
    start = total(forecast)
    return dict(n=int(mask.sum()), raw=total(actual), expected=start, shuffled=total(independent),
        belowMass=int((mask&(expected['hours']==0)).sum()),
        silent=int((mask&(obs['hours']==0)&(expected['hours']>0)).sum()),
        supportedRaw=total(obs['supportedStarts']), supportedExpected=total(expected['supportedStarts']),
        hours=total(obs['hours']), expectedHours=total(expected['hours']),
        joins=total(expected['joins']), shuffledJoins=total(other['joins']),
        supportedPairs=int(total(expected['supportSteps'])), pairs=(YEAR-1)*int(mask.sum()))


def rollup(partition,obs,both):
    ids,inv=np.unique(partition[partition>=0],return_inverse=True)
    assert len(ids)
    order=np.argsort(inv,kind='stable')
    limits=np.r_[0,np.bincount(inv,minlength=len(ids)).cumsum()]
    def sum_by(x):
        values=x[partition>=0][order]
        return np.array([fsum(values[a:b]) for a,b in zip(limits[:-1],limits[1:],strict=True)])
    headers={k:sum_by(v) for k,v in both.items()}
    realized=sum_by(obs['starts'])
    expected=headers['starts']
    positive=expected>0
    assert (realized[~positive]==0).all()
    return dict(regions=len(ids),active=int((realized>0).sum()),possible=int(positive.sum()),
        possibleSupported=int((headers['supportedStarts']>0).sum()),
        silent=int((positive&(realized==0)).sum()),sum=fsum(expected),
        field=content(dict(ids=ids,**headers)))


def parts(table,x,k):
    blocks=[]
    for j in range(0,len(x),1024):
        blocks.append(evaluate(table,x[j:j+1024],k))
    a,b,c=zip(*blocks,strict=True)
    join=lambda d:{k:np.concatenate([z[k] for z in d]) for k in d[0]}
    return join(a),join(b),np.concatenate(c)


def test(root,p,t,index):
    folder,meta,pulse,mesh,annual,sky=load(root,index)
    speed=unpack(folder/f"{meta['seed']}-conditional-series.npz")
    assert content(speed)==sky['arms']['conditional']['signature']
    extra=confidence(pulse,speed)
    s,m,ctx=source(root,p,index)
    assert content(dict(ctx=ctx))==meta['context']
    assert meta['law']==content(t) and s.s==meta['seed'] and m['streams']['macroGeographySeed']==meta['stream']
    wet=~pulse['land']
    rim=np.zeros(N,dtype=bool)
    edge=wet[p.i]!=wet[p.j]
    rim[p.i[edge]]=True
    rim[p.j[edge]]=True
    masks=dict(water=wet,coast=wet&rim,land=~wet,polar=wet&(abs(np.sin(p.lat))>=np.sin(np.deg2rad(66.56))))
    x=ctx.reshape(N,ANNUAL,-1)
    levels={}
    cache={}
    for j,k in enumerate(LEVELS):
        expected,other,outside=parts(t,x,k)
        assert np.array_equal(outside,pulse['outside'])
        row=pulse['conditional'][:,2+j,:]
        obs=dict(starts=row[:,0],hours=extra[:,j,0],supportedStarts=extra[:,j,2])
        assert (expected['hours'][obs['hours']>0]>0).all()
        assert (expected['supportedStarts'][obs['supportedStarts']>0]>0).all()
        assert np.all(expected['starts']<=other['starts']+1.e-12)
        a,b,c=evaluate(t,x[::-127],k)
        assert np.array_equal(outside[::-127],c)
        for ref,result in [(expected,a),(other,b)]:
            for field,value in result.items():
                assert np.array_equal(value,ref[field][::-127])
        zones={name:measure(mask,expected,other,obs) for name,mask in masks.items()}
        regions={name:rollup(mesh[name],obs,expected) for name in SETS}
        for z in ('rock','climate'):
            np.testing.assert_allclose(regions[z]['sum'],regions['sea']['sum']+regions['drainage']['sum'],rtol=2.e-15)
        levels[str(k)]=dict(zones=zones,regions=regions)
        for field,value in expected.items():
            cache[str(j)+'_'+field]=value
        print(index,k,[(z,round(q['raw']),round(q['expected']),round(q['shuffled']))for z,q in zones.items()],
              regions['climate']['silent'],file=sys.stderr,flush=True)
    path=folder/f"{meta['seed']}-expected-wind.npz"
    save(str(path),**cache)
    assert content(cache)==content(unpack(path))
    head={k:meta[k]for k in ('i','seed','W','streams','context','clock','law','origin','certificate','fields','coordinates')}
    return dict(**head,version=VERSION,result=content(cache),levels=levels)


if __name__=='__main__':
    root=Path(sys.argv[1])
    table=get(root)
    p=Planet()
    print(json.dumps([test(root,p,table,i)for i in (list(map(int,sys.argv[2:])) or PRIMARY)],indent=1,allow_nan=False))
