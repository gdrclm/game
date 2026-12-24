"""Independent ERA5 temporal + withheld-sector validation of synoptic analogues."""
from pathlib import Path
import sys
import json
import numpy as np
from scipy.spatial import cKDTree
from blocks import KEYS,WIDTH,Q,PER,LEVELS
from wind_analogues import addresses
from proof4 import fingerprint

VERSION='phase2-lab-synoptic-2'
NAMES=('gale','storm')
SOURCES=('x','site','year','width','ice','gale','storm','speed')


def take(d,mask):
    return {k:v[mask] for k,v in d.items()}


def load(root,years):
    d={k:[] for k in SOURCES}
    for y in years:
        with np.load(root/f'blocks-{y}.npz',allow_pickle=False) as archive:
            for k in SOURCES:
                d[k].append(archive[k])
            d.setdefault('period',[]).append(np.arange(len(archive['site']))%(Q*PER))
    return {k:np.concatenate(v) for k,v in d.items()}


def weighted(v,w):
    return np.average(v,axis=0,weights=w)


def measurement(a,w):
    blocks,above,starts,whole,duration,intensity,peak=weighted(a,w)
    return dict(blockRate=float(blocks),fraction=float(above/WIDTH),startsPerDay=float(starts/10),
        completePerBlock=float(whole),hoursPerComplete=float(duration*6/whole) if whole else None,
        meanEventPeak=float(intensity/whole) if whole else None,meanBlockPeak=float(peak))


class Analogues:
    def __init__(self,data,omit=()):
        d=data['x']
        assert np.isfinite(d).all() and (data['width']>0).all()
        self.cols=[k for k in range(d.shape[1]) if k not in omit]
        self.data=data
        self.mean=weighted(d,data['width'])
        self.sd=np.sqrt(weighted((d-self.mean)**2,data['width']))
        if (self.sd<=0).any():
            raise ValueError('unsupported matching context')
        self.low=d.min(0)
        self.high=d.max(0)
        self.k=int(np.ceil(np.sqrt(len(d))))
        self.tree=cKDTree(self.scale(d))
        self.unc={k:weighted(data[k],data['width']) for k in NAMES}
        self.w=data['width']

    def scale(self,x):
        if not (x.ndim==2 and x.shape[1]==len(KEYS) and np.isfinite(x).all()):
            raise ValueError('invalid atmospheric context')
        return ((x-self.mean)/self.sd)[:,self.cols]

    def distance(self,x,k):
        dist,idx=self.tree.query(self.scale(x),k=k)
        # Exact ties are resolved by the immutable archive order.
        if (dist[:,1:]==dist[:,:-1]).any():
            order=np.lexsort((idx,dist),axis=1)
            idx=np.take_along_axis(idx,order,axis=1)
            dist=np.take_along_axis(dist,order,axis=1)
        return dist,idx

    def forecast(self,x,u,choices):
        n=len(x)
        assert np.all((u>=0)&(u<1)) and u.shape==(n,)
        fields=np.column_stack([self.data[k] for k in NAMES])
        weights=self.w
        result={k:dict(library=np.empty(n,np.int64),radius=np.empty(n),values=np.empty((n,fields.shape[1]))) for k in choices}
        for start in range(0,n,512):
            sl=slice(start,start+512)
            dist,idx=self.distance(x[sl],max(choices))
            for k,v in result.items():
                index=idx[:,:k]
                w=weights[index]
                cdf=w.cumsum(1)
                slot=(cdf<u[sl,None]*cdf[:,-1:]).sum(1)
                assert np.all(slot<k)
                v['library'][sl]=index[np.arange(len(index)),slot]
                v['radius'][sl]=dist[:,k-1]
                v['values'][sl]=np.einsum('ij,ijk->ik',w,fields[index])/cdf[:,-1:]
        return result


def events(a,key):
    return a[:,NAMES.index(key)*7:NAMES.index(key)*7+7]


def score(h,test,fit,select):
    if not select.any():
        return None
    ids=fit['library'][select]
    weights=test['width'][select]
    checks={}
    for key in NAMES:
        prior=h.unc[key][0]
        target=test[key][select]
        forecast=events(fit['values'][select],key)
        actual=target[:,0]
        def loss(prob):
            return float(weighted((actual-prob)**2,weights))
        checks[key]=dict(observed=measurement(target,weights),expected=measurement(forecast,weights),
            draw=measurement(h.data[key][ids],weights),brier=loss(forecast[:,0]),unconditional=loss(prior),
            blocks=int(actual.sum()),missed=int(actual[forecast[:,0]==0].sum()))
    return dict(n=len(weights),radiusMedian=float(np.median(fit['radius'][select])),scores=checks)


def pairs(test,idx):
    # Positive x neighbour only with true longitude adjacency, never between arbitrary rows.
    cells=test['site']
    key=cells*Q*PER+test['period']
    to=((cells+64)%(128*64))*Q*PER+test['period']
    assert np.all(np.diff(key)>0)
    pos=np.searchsorted(key,to)
    ok=(pos<len(key))&(key[np.minimum(pos,len(key)-1)]==to)
    left=np.flatnonzero(ok&idx)
    right=pos[left]
    same=idx[right]
    return left[same],right[same]


def coherence(h,test,fit,idx):
    i,j=pairs(test,idx)
    if not len(i):
        return None
    weights=test['width'][i]
    def measured(x,y):
        active=x.sum(1)+y.sum(1)
        common=(x&y).sum(1)
        support=np.dot(active,weights)
        return dict(activeSlots=int(active.sum()),jointSlots=int(common.sum()),
            companionRate=float(2*np.dot(common,weights)/support) if support else None)
    a=fit['library']
    out=dict(pairs=len(i))
    for k,bound in zip(NAMES,LEVELS,strict=True):
        real=test['speed']>=bound
        model=h.data['speed']>=bound
        out[k]=dict(observed=measured(real[i],real[j]),draw=measured(model[a[i]],model[a[j]]))
    return out


def evaluate(h,test,seed):
    x=test['x']
    address=[f'{VERSION}/{s}/{t}' for s,t in zip(test['site'],test['period'],strict=True)]
    u=addresses(seed,address)
    assert np.array_equal(u,addresses(seed,address[::-1])[::-1])
    outside=(x<h.low)|(x>h.high)
    inside=~outside.any(1)
    k=h.k
    fits=h.forecast(x,u,[k,k//2,k*2])
    fit=fits[k]
    report=dict(total=len(x),inside=int(inside.sum()),outside=dict(zip(KEYS,outside.sum(0).tolist())),
        areaFraction=float(weighted(inside,test['width'])),all=score(h,test,fit,np.ones(len(x),bool)),
        inRange=score(h,test,fit,inside),half=score(h,test,fits[k//2],inside),double=score(h,test,fits[k*2],inside),
        iceAtCentre=score(h,test,fit,inside&(test['ice']>0)),noIceAtCentre=score(h,test,fit,inside&(test['ice']==0)),
        coherence=coherence(h,test,fit,inside),draw=fingerprint(fit['library'].tolist()))
    # Fixed, non-selected subset for interventions; no need to requery the whole grid.
    picked=np.flatnonzero(inside)[::113]
    sample=take(test,picked)
    start={a:b[picked] for a,b in fit.items()}
    select=np.ones(len(picked),bool)
    report['control']=dict(n=len(picked),reference=score(h,sample,start,select))
    for name,drop in (('T',[0]),('vapour',[1]),('pressure',[2]),('wind',[3]),('latitude',[4]),('season',[5,6])):
        simpler=Analogues(h.data,drop)
        ux=u[picked]
        without=simpler.forecast(x[picked],ux,[k])[k]
        alt=x[picked].copy()
        if len(drop)==1:
            j=drop[0]
            alt[:,j]=(h.high[j]+h.low[j])-alt[:,j]
        else:
            alt[:,drop]*=-1.
        shifted=h.forecast(alt,ux,[k])[k]
        # Check that omitting the altered source removes the effect.
        empty=simpler.forecast(alt,ux,[k])[k]
        assert all(np.array_equal(empty[key],without[key]) for key in empty)
        values={}
        for key in NAMES:
            before=events(start['values'],key)[:,0]
            after=events(shifted['values'],key)[:,0]
            values[key]=dict(shifted=int(np.sum(before!=after)),
                delta=float(weighted(abs(before-after),sample['width'])),
                brierWithout=score(h,sample,without,select)['scores'][key]['brier'])
        report['control'][name]=dict(distinct=int((shifted['library']!=start['library']).sum()),
            excludedEqual=True,scores=values)
    restore=h.forecast(x[picked],u[picked],[k])[k]
    assert all(np.array_equal(restore[key],start[key]) for key in start)
    report['control']['restored']=True
    return report


def training(root):
    d=load(root,[2019,2020])
    return Analogues(take(d,d['site']//64<96))


def main(root,q):
    h=training(root)
    test=load(root,[2021])
    stream=json.loads((q/'cosine-1'/'2027808484.json').read_text())['streams']
    assert len(stream)==len(set(stream.values()))==14
    seed=stream['macroGeographySeed']
    tests={}
    for label,mask in [('time',test['site']//64<96),('sector',test['site']//64>=96)]:
        other=take(test,mask)
        if label=='sector':
            assert not np.intersect1d(other['site'],h.data['site']).size
        assert not np.intersect1d(other['year'],h.data['year']).size
        tests[label]=evaluate(h,other,seed)
        print(label,'complete',file=sys.stderr,flush=True)
    return dict(version=VERSION,root=2027808484,seed=seed,features=KEYS,
        training=len(h.w),k=h.k,ranges=np.stack([h.low,h.high],axis=1).tolist(),tests=tests)


if __name__=='__main__':
    print(json.dumps(main(*map(Path,sys.argv[1:3])),indent=1,allow_nan=False))
