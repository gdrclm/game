"""Pinned 2x2 interventions, independent wind operator and wet exposure on the same addresses."""
import json
import sys
from pathlib import Path
import numpy as np
from physical_access import E,states,bind,Planet,content,read
from marine_verify import change,trial,unpack
from wind_native import build,diagnose,law,moments,save,decode
from background import opened

TERMS=('precip','rain','snowfall','melt','sublimation','evap','airDeficit','runoff','terminal','convective','availableEnergy')


def identity(row,arm):
    original,name,_,mode=trial(arm)
    if not (row['seed']==original['seed'] and row['mode']==mode and row['relation']['arm']==name
            and row['surface']==original['surface'] and row['carrierKey']==original['carrierKey']):
        raise ValueError('incompatible contrast')


def witness(out,p,table,h,row,reference=None):
    s=row['seed']
    m,x,o,_,fields,atlas,_=bind(p,out,row)
    n=m['steps']
    assert m['flow']['carrier']==row['carrierKey'] and m['flow']['flux']==row['flux']
    a=build(p,m,x,o,atlas)
    sig=content(dict(ctx=a))
    dry=x['z']>0
    coast=(~dry)&dry[p.neighbors].any(1)
    groups=diagnose(table,h,a.reshape(-1,9))[0]
    part={k:v.reshape(a.shape[:-1]) for k,v in groups.items()}
    node=part['leaf']
    exterior=((a<h['low'][node])|(a>h['high'][node]))
    assert np.array_equal(exterior.any(3),part['offLeaf'])
    evidence=content(part)
    store=out/row['mode']/f'{s}-wind-load.npz'
    if reference is not None:
        assert (reference['signature']==sig and row['origin']==reference['origin'] and
                reference['calendar']==m['mode'] and evidence==reference['evidence']==content(unpack(store)))
    else:
        save(str(store),**part)
        assert content(unpack(store))==evidence
    wet=opened(fields['tick'],n).transpose(2,0,1)/n
    assert (wet[dry]==0).all()
    def metrics(ix):
        peak=part['peak'][ix]
        obs=wet[ix]
        media=obs>0
        def count(k):
            return int(part[k][ix].sum())
        return dict(cells=int(ix.sum()),blocks=peak.size,anyOff=count('offLeaf'),byAxis=exterior[ix].sum((0,1,2)).tolist(),
                    missing=count('missing'),outside=count('outside'),meanPeak=float(peak.mean()),
                    meanGale=float(part['gale'][ix].mean()),meanStorm=float(part['storm'][ix].mean()),
                    wetCount=int(media.sum()),wetOutside=int((part['outside'][ix]&media).sum()),
                    wetMissing=int((part['missing'][ix]&media).sum()),
                    weightedPeak=float(np.average(peak,weights=obs)) if media.any() else None,
                    weightedOff=float(np.average(exterior[ix,:,:,1],weights=obs)) if media.any() else None)
    proof=dict(seed=s,origin=row['origin'],calendar=row['mode'],signature=sig,load=evidence,mechanical=content(h),
        formula=content(table),land=metrics(dry),sea=metrics(~dry),coast=metrics(coast))
    key=content(dict(fixed=a[:,:,:,[0,2,3,4,5,6,7,8]],dry=dry))
    return dict(info=proof,wet=wet,dry=dry,coast=coast,data=part,key=key,obs=o,ctx=a,steps=n)


def contrasts(b,r):
    assert b['key']==r['key'] and b['info']['seed']==r['info']['seed']
    return dict(before=b['info']['origin'],after=r['info']['origin'],fixed=b['key'],**measure(b,r))


def measure(b,r):
    assert np.array_equal(b['dry'],r['dry']) and np.array_equal(b['coast'],r['coast'])
    dry=b['dry']
    def summarize(ix):
        def count(key):
            return int(np.count_nonzero(b['data'][key][ix]!=r['data'][key][ix]))
        v0,v1=(a['data']['peak'][ix] for a in (b,r))
        w0,w1=(a['wet'][ix] for a in (b,r))
        dv=v1-v0
        def mean(v):
            return float(v.mean())
        interaction=(w1-w0)*dv
        driver=w0*dv
        timing=(w1-w0)*v0
        allchange=v1*w1-v0*w0
        assert np.allclose(driver+timing+interaction,allchange,atol=2.e-15,rtol=0.)
        return dict(changedGroups=count('leaf'),changedPeak=count('peak'),changedGale=count('gale'),
            changedStorm=count('storm'),blocks=v0.size,peakDiff=mean(dv),max=float(abs(dv).max()),
            meanAbsolute=mean(abs(dv)),changedAvailability=int(np.count_nonzero(w1!=w0)),
            availabilityL1=mean(abs(w1-w0)),exposureDiff=mean(allchange),response=mean(driver),
            timing=mean(timing),both=mean(interaction),peakAnnualMax=float(abs(dv.mean((1,2))).max()))
    return dict(sea=summarize(~dry),land=summarize(dry),coast=summarize(b['coast']),
                hydrology=change(b['obs'],r['obs']))


def time_contrast(table,b,r):
    # Different temporal quadrature of the same annual forcing is a separate
    # intervention. Do not equate its temperatures or its source hash to the old ones.
    assert b['steps']*2==r['steps'] and b['info']['seed']==r['info']['seed']
    assert np.array_equal(b['ctx'][...,2:],r['ctx'][...,2:])
    def swap(x,y):
        sample=x['ctx'].copy()
        sample[...,0]=y['ctx'][...,0]
        codes=decode(table,sample.reshape(-1,9)).reshape(sample.shape[:-1])
        return int(np.count_nonzero(codes!=x['data']['leaf']))
    change=abs(b['ctx'][...,0]-r['ctx'][...,0])
    return dict(initial=b['info']['origin'],final=r['info']['origin'],
         steady=content(dict(features=b['ctx'][...,2:])),
         coarse=b['key'],refined=r['key'],temperatureMaxK=float(change.max()),
         temperatureMeanK=float(change.mean()),thermalAtOriginal=swap(b,r),thermalAtRefined=swap(r,b),
         response=measure(b,r))


def crossed(b,t,d,c):
    def stats(x):
        return dict(min=float(x.min()),max=float(x.max()),mean=float(x.mean()),meanAbsolute=float(abs(x).mean()),
                    positive=int((x>0).sum()),negative=int((x<0).sum()))
    result={}
    for k in (*TERMS,'peak','gale','storm'):
        before,split,surface,both=(r['obs'][k][8:].sum(0) if k in TERMS else r['data'][k].mean((1,2))
                                   for r in (b,t,d,c))
        total=both-before
        interaction=(both-split)-(surface-before)
        # Cancellation in a difference of O(1e10) J/m2 is bounded by the
        # input scale, not by the size of the remaining response.
        ulp=np.spacing(np.maximum.reduce([abs(q) for q in (before,split,surface,both)]))
        residual=abs(total-((surface-before)+(split-before)+interaction))
        assert np.isfinite(ulp).all() and np.all(residual<=8*ulp)
        result[k]=dict(split=stats(split-before),surface=stats(surface-before),
                       interaction=stats(interaction),joint=stats(total),residual=float(residual.max()),
                       inputUlp=float(np.max(residual/ulp)))
    return result


def perform(out,rows,keys):
    p=Planet()
    table=law(out)
    h,_=moments(out,table)
    wind=read(E/'wind-native.json')
    result=[]
    for i,ids in ((0,[0,2,3,4]),(1,[1])):
        current=[j for j in ids if j in keys]
        if not current:
            continue
        b=witness(out,p,table,h,states()[i],wind[i])
        record=dict(base=b['info'],arms=[],effects=[])
        samples={}
        for j in current:
            row=rows[j]
            identity(row,j)
            u=witness(out,p,table,h,row)
            record['arms'].append(u['info'])
            control=b
            if j==4:
                control=witness(out,p,table,h,states()[2])
                record['finerBase']=control['info']
                record['controlRefinement']=time_contrast(table,b,control)
            assert row['before']==control['info']['origin']
            response=contrasts(control,u)
            assert row['response']==response['hydrology']
            record['effects'].append(response)
            samples[j]=u
            print(j,row['mode'],u['info']['sea']['byAxis'][1],response['sea']['changedPeak'],flush=True,file=sys.stderr)
        if {0,2,3}<=set(samples):
            record['interaction']=crossed(b,samples[2],samples[3],samples[0])
        if {0,4}<=set(samples):
            record['refinement']=time_contrast(table,samples[0],samples[4])
        result.append(record)
        del b,samples,u
    return result


if __name__=='__main__':
    out=Path(sys.argv[1])
    rows=read(E/'marine-column.json') if len(sys.argv)<3 else read(Path(sys.argv[2]))
    print(json.dumps(perform(out,rows,range(len(rows))),allow_nan=False,indent=1))
