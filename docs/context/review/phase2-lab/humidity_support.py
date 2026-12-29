"""Conditional vapour support at equal near-surface temperature, independent of W4 leaf selection."""
from pathlib import Path
import numpy as np
import sys
import json
from weather_archive import TRAIN,source
from physical_access import E,read,content,states,Planet,bind
from background import opened,exclude

P=(0,.01,.10,.50,.90,.99,1.)
WIDTHS=(.5,1.,2.)


def quantile(v,w):
    i=np.argsort(v,kind='stable')
    u=np.cumsum(w[i])
    return np.interp(np.array(P)*u[-1],u,v[i])


def sample(out,year,training):
    h=source(out,year)
    sea=h['dry']==0
    if training:
        sea&=np.arange(len(sea))<96*64
    a=h['x'][sea]
    return a[:,:,:,:2].reshape(-1,2),np.repeat(h['area'][sea],36)


def bins(data,w,width):
    labels=np.floor(data[:,0]/width).astype(int)
    return {int(k):quantile(data[labels==k,1],w[labels==k]) for k in np.unique(labels)}


def lookup(data,band,width,w):
    label=np.floor(data[:,0]/width).astype(int)
    key=np.array(sorted(band))
    block=np.full((label.max()+1,len(P)),np.nan)
    for k in key:
        if k<len(block):
            block[k]=band[k]
    q=block[label]
    v=data[:,1]
    strength=w.sum()
    obs=w*np.isfinite(q[:,0])
    assert strength>0 and obs.sum()>0
    lo=(obs[:,None]*(v[:,None]<q)).sum(0)/obs.sum()
    hi=(obs[:,None]*(v[:,None]>q)).sum(0)/obs.sum()
    def summary(k,mode):
        select=obs*((v<q[:,k]) if mode=='low' else (v>q[:,k]))
        return dict(n=int((select>0).sum()),fraction=float(select.sum()/obs.sum()))
    return dict(observed=int((w>0).sum()),unknownFraction=float(1-obs.sum()/strength),
            low=summary(0,'low'),high=summary(-1,'high'),below=lo.tolist(),above=hi.tolist(),
            errorKgM2=float(np.nansum((v-q[:,3])*obs)/obs.sum())),q


def training(out):
    data,w=(np.concatenate(seq) for seq in zip(*(sample(out,y,True) for y in TRAIN)))
    return {z:bins(data,w,z) for z in WIDTHS}


def inspect(out,row,p,ref):
    m,x,obs,_,tick,atm,_=bind(p,out,row)
    return inspect_fields(p,ref,row,m,x,obs,tick,atm)


def inspect_fields(p,ref,row,m,x,obs,tick,atm):
    if row["source"]!=content(atm) or row["mode"]!=m["mode"] or row["seed"]!=m["seed"]:
        raise ValueError("unbound source")
    mask=x['z']<=0
    n=m['steps']
    sea=np.flatnonzero(mask)
    t,v,cap=[exclude(atm[key][:,:,sea]) for key in ('temperatureK','vapourKgM2','capacityKgM2')]
    assert np.all(v<=cap+1.e-10) and np.all(cap>0)
    ratio=v/cap
    hot=opened(tick['tick'],n)[:,:,sea]
    assert np.all((hot>=0)&(hot<=n))
    share=hot.ravel()/n
    data=np.stack([t,v],3).reshape(-1,2)
    result=dict(seed=m['seed'],origin=row['origin'],mode=m['mode'],wetCells=len(sea),measured=content(atm),
                support={},slices={})
    for width in WIDTHS:
        record,q=lookup(data,ref[width],width,share)
        result['support'][str(width)]=record
        if width==1.:
            signed=np.sign(v.ravel()-q[:,3])
            low=(data[:,1]<q[:,0]).reshape(t.shape)
            high=(data[:,1]>q[:,-1]).reshape(t.shape)
            partial=(hot>0)&(hot<n)
            coast=(~mask[p.neighbors[sea]]).any(1)
            assert np.isfinite(signed[hot.ravel()>0]).all() or record['unknownFraction']>0
            inside=np.isfinite(q[:,0]).reshape(t.shape)
            def summary(a):
                valid=a&inside
                if not valid.any():
                    return None
                return dict(blocks=int(valid.sum()),ratio=np.quantile(ratio[valid],P).tolist(),
                    full=int((ratio[valid]>=1-1.e-12).sum()),high=int(high[valid].sum()),low=int(low[valid].sum()),
                    vapour=np.quantile(v[valid],P).tolist(),capacity=np.quantile(cap[valid],P).tolist())
            for k,select in dict(water=hot>=0,closed=hot==0,open=hot==n,partial=partial,
                    coast=(hot==n)&coast,away=(hot==n)&~coast,warm=(hot==n)&(t>=273.15),
                    excess=(hot==n)&high,deficit=(hot==n)&low).items():
                result['slices'][k]=summary(select)
            result['ratioAtSource']=np.quantile(obs['saturation'][8:,sea],P).tolist()
            globalIndex=((hot>0)&(low|high)).sum((0,1))
            result['neverOutside']=int(((globalIndex==0)&(hot.sum((0,1))>0)).sum())
            result['everyOpenOutside']=int(((globalIndex==(hot>0).sum((0,1)))&(globalIndex>0)).sum())
    print(m['seed'],m['mode'],result['support']['1.0']['low'],result['support']['1.0']['high'],file=sys.stderr,flush=True)
    return result


def main(out):
    refs=training(out)
    result=dict(probability=P,width=WIDTHS,reference={},worlds=[])
    for y in (2021,2018,2017):
        a,b=sample(out,y,False)
        result['reference'][y]={z:lookup(a,refs[z],z,b)[0] for z in WIDTHS}
    p=Planet()
    result['worlds']=[inspect(out,t,p,refs) for t in states()]
    return result


if __name__=='__main__':
    print(json.dumps(main(Path(sys.argv[1])),indent=1,allow_nan=False))
