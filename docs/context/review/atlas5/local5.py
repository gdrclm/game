"""Pointwise interpretation of completed climate measurements, before regional summaries."""
import sys
import json
from pathlib import Path
import numpy as np
from lab5 import HOME
from footprint5 import local
from certified5 import frozen
from simulation import save,emit,Planet,N
from proof4 import fingerprint,read,unpack
from ledger5 import content
from fresh4 import sample
from bands4 import inputs
from terrain4 import ribbon,partition
from tiles import surface

FORMAT='atlas5-local-climate-1'
FIELDS=['coldSignal','heatSignal','humiditySignal','drynessSignal','climateExposureSignal',
        'seasonalityStrength','annualSwingStrength','environmentalCycleClarity']


def shared(x):
    """Phase-matched minimum masses and the subset above each year's uniform rate."""
    if x.ndim!=2 or len(x)!=12 or not np.isfinite(x).all() or x.min()<0:
        raise ValueError('incomplete or negative seasonal mass')
    a=x[4:8]
    b=x[8:12]
    common=np.minimum(a,b)
    peak=np.maximum(0.,np.minimum(a-a.mean(0),b-b.mean(0)))
    if not (np.all(peak<=common) and np.isfinite(peak).all()):
        raise ValueError('inconsistent pulse mass')
    return common,peak


def summaries(mask,values):
    if (mask.shape!=(len(values),) or mask.dtype.kind not in 'iu' or mask.min()<0 or mask.max()>=len(values)
        or not np.isfinite(values).all() or values.ndim!=2 or values.shape[1]!=len(FIELDS)):
        raise ValueError('scoring support')
    labels,inv,count=np.unique(mask,return_inverse=True,return_counts=True)
    total=np.zeros((len(labels),len(FIELDS)))
    np.add.at(total,inv,values)
    mean=total/count[:,None]
    return labels,count,mean


def verify(mask,values):
    if values.shape!=(N,len(FIELDS)) or not np.all((values>=0)&(values<=1)):
        raise ValueError('invalid numerical fields')
    before=content({'local':values})
    labels,n,means=summaries(mask,values)
    groups=partition(mask)
    assert np.array_equal(labels,list(groups))
    assert np.array_equal(n,list(map(len,groups.values())))
    assert np.allclose(means,[values[idx].mean(0) for idx in groups.values()],rtol=0.,atol=2.e-15)
    target=values.mean(0)
    error=0.
    # Split, merge, rename, and reverse traversal without rewiring any physical inputs.
    for regroup in (mask,np.arange(N),np.zeros(N,dtype=int),N-mask-1):
        for step in (1,-1):
            ids,size,summary=summaries(regroup[::step],values[::step])
            assert size.sum()==N
            error=max(error,float(abs(target-(summary*size[:,None]).sum(0)/N).max()))
    if error>1e-12 or content({'local':values})!=before:
        raise ArithmeticError('regional integral or support')
    return dict(anchors=labels,areaCells=n,mean=means),error


def controls():
    q=np.zeros((12,2))
    q[[4,8]]=[8.,8.]
    q[:,1]=1.
    common,wave=shared(q)
    assert np.array_equal(common.sum(0),[8.,4.]) and np.array_equal(wave.sum(0),[6.,0.])
    rotated=q.copy()
    rotated[8:]=np.roll(q[8:],1,axis=0)
    assert np.array_equal(shared(rotated)[0].sum(0),[0.,4.])
    assert not shared(rotated)[1].any()
    assert np.allclose(shared(q*1e-40)[1],wave*1e-40,rtol=1.e-14,atol=0.)
    assert not shared(q*0)[0].any()
    assert np.array_equal(shared(q)[1],wave)
    bad=0
    for damaged in (-q,q[:-1],q+np.nan,q+np.inf):
        try:
            shared(damaged)
        except ValueError:
            bad+=1
    assert bad==4
    return dict(undiminished=wave.sum(0).tolist(),attenuated=shared(q*1.e-40)[1].sum(0).tolist(),
                delayed=shared(rotated)[1].sum(0).tolist(),zero=True,reject=bad)


def inspect(p,q,record):
    m,x,o,w,_=frozen(p,q,record)
    seed=m['seed']
    area=surface(p,x,o)
    climate=inputs(p,x,o)
    _,band,*_=ribbon(p,area,x,o,climate)
    v=local(p,FIELDS,area,climate,o)
    summary,error=verify(band,v)
    arrays=dict(value=v,band=band,**summary)
    table={}
    for channel in ('precip','rain','melt'):
        common,pulse=shared(o[channel])
        arrays[channel+'CommonKgM2']=common
        arrays[channel+'PulseKgM2']=pulse
        table[channel]=dict(common=sample(common.sum(0)),pulse=sample(pulse.sum(0)),
              anyCommon=int(np.sum(common.sum(0)>0)),anyPulse=int(np.sum(pulse.sum(0)>0)))
    comparison=q/'footprint'/m['mode']/f'{seed}.npz'
    if comparison.exists():
        a=unpack(comparison)
        assert np.array_equal(a['new'],band) and np.array_equal(a['newLocal'],v)
    key=content(arrays)
    total=arrays['precipCommonKgM2'].sum(0)
    result=dict(seed=seed,version=FORMAT,mode=m['mode'],physical=fingerprint(m),data=key,
         units='kg/m2',fields=FIELDS,labels=len(summary['anchors']),integralMax=error,
         localMean=v.mean(0).tolist(),regionalMean=np.average(summary['mean'],axis=0,weights=summary['areaCells']).tolist(),
         repeated=table,noCommonRainfall=int(np.sum(total==0)),traces=int(np.sum((total>0)&(total<1e-9))))
    stage=q/'local'/m['mode']
    stage.mkdir(exist_ok=True,parents=True)
    save(stage/f'{seed}.npz',**arrays)
    emit(stage/f'{seed}.json',result)
    return result


if __name__=='__main__':
    p=Planet()
    result=[inspect(p,Path(sys.argv[1]),r) for filename in sys.argv[2:] for r in read(Path(filename))]
    print(json.dumps(dict(controls=controls(),worlds=result),allow_nan=False,indent=1))
