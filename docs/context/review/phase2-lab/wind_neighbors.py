"""Physical nearest-neighbour support independently of event-law partitions, no readmission."""
from pathlib import Path
import numpy as np
from scipy.spatial import cKDTree
import json,sys
from wind_gauge_fit import check,cases,build,bind,PRIMARY,SITES,Planet,content,read,E,matched
from weather_archive import FEATURE_NAMES,source,TRAIN,split
from wind_material import decode_material,get,material
from wind_lines import receipts,events,unpack,LEVELS

VERSION='lab-direct-wind-support-1'
OFF=96*64
NAMES=('water','mixed','land')
COLUMNS=(0,1,2,3,4,7,8)
PERCENT=(.5,.9,.99)


def weighted(x,w):
    order=np.argsort(x,kind='stable')
    acc=np.cumsum(w[order])
    assert acc[-1]>0 and (w>=0).all()
    return x[order[np.searchsorted(acc,np.array(PERCENT)*acc[-1])]].tolist()


def quarters(x):
    a=x[:,5:7]
    tag=np.asarray([[1,0],[0,1],[-1,0],[0,-1]])
    ix=np.argmax(a@tag.T,axis=1)
    assert np.array_equal(a,tag[ix])
    return ix


class Support:
    def __init__(self,x,w):
        data={}
        code=4*material(x)+quarters(x)
        for k in range(12):
            rows=x[code==k][:,COLUMNS]
            weight=w[code==k]
            assert len(rows)>0 and (weight>0).all()
            mean=np.average(rows,weights=weight,axis=0)
            scale=np.sqrt(np.average((rows-mean)**2,weights=weight,axis=0))
            fixed=np.ptp(rows,axis=0)==0.
            assert np.all(scale[~fixed]>0)
            scale[fixed]=1.
            data[k]=(rows,scale,fixed,cKDTree((rows-mean)/scale),mean)
        self.data=data

    def query(self,x):
        if x.ndim!=2 or x.shape[1]!=len(FEATURE_NAMES) or not np.isfinite(x).all():
            raise ValueError('invalid support')
        kind=material(x)
        code=4*kind+quarters(x)
        best=np.empty(len(x))
        fields=np.empty((len(x),len(COLUMNS)))
        for k,(rows,scale,fixed,tree,center) in self.data.items():
            idx=np.flatnonzero(code==k)
            if not len(idx):
                continue
            z=x[idx][:,COLUMNS]
            if not np.all(z[:,fixed]==rows[:1,fixed]):
                raise ValueError('no variation in baseline')
            d,j=tree.query((z-center)/scale,k=1,workers=1)
            energy=((z-rows[j])/scale)**2
            np.testing.assert_allclose(d**2,energy.sum(1),atol=1.e-12,rtol=2.e-13)
            best[idx]=d
            fields[idx]=energy
        return kind,best,fields

    def description(self):
        return [dict(material=NAMES[k//4],season=k%4,samples=len(r),sigma=np.where(f,0.,s).tolist())
                for k,(r,s,f,t,m) in self.data.items()]


def samples(archive,aligned,g):
    x=archive['x']
    if aligned:
        x=matched(x,g,'both')
    return x.reshape(-1,len(FEATURE_NAMES)),np.repeat(archive['area'],36)


def fit(root,g,aligned):
    records=read(E/'wind-law.json')['train']
    parts=[]
    for year,row in zip(TRAIN,records,strict=True):
        a=source(root,year)
        assert content(a)==row['hash'] and year==row['year']
        x,w=samples(a,aligned,g)
        parts.append((x[:OFF*36],w[:OFF*36]))
        assert np.array_equal(parts[-1][1],split(a,0,96)[2])
    return Support(*[np.concatenate(v) for v in zip(*parts,strict=True)])


def decode(t,x):
    labels,k=decode_material(t,x)
    low,high=t['bands'][labels].transpose(1,0,2)
    outside=((x<low)|(x>high)).any(1)
    pred=np.array([(1-t['cdf'][labels,int(round(10*m))-1]) for m in LEVELS]).T
    assert (pred>=-1.e-15).all()
    return outside,pred,k


def summary(d,squared,limits,w,off,forecast,actual=None):
    take=w>0
    if not take.any():
        return None
    d,w,off,forecast,squared=[x[take]for x in (d,w,off,forecast,squared)]
    volume=float(w.sum())
    w=w/volume
    if actual is not None:
        actual=actual[take]
    near=d<=limits[1]
    result=dict(volume=volume,quantiles=weighted(d,w),mean=float(w@d),
           beyond=float(w@(d>limits[-1])),shareNear=float(w@near),offLeaf=float(w@off),
           offButNear=float(w@(near&off)),insideButFar=float(w@(~near&~off)),
           squareByField=(w@squared).tolist())
    groups={}
    if actual is not None:
        for name,ids in [('near',near),('far',~near),('out',off),('in',~off)]:
            if not ids.any():
                continue
            y=actual[ids]
            prob=w[ids]/w[ids].sum()
            pred=forecast[ids]
            groups[name]=dict(mass=float(w[ids].sum()),observed=(prob@y).tolist(),
                expected=(prob@pred).tolist(),absolute=(prob@abs(pred-y)).tolist(),
                brier=(prob@(pred*pred+y*(1-2*pred))).tolist(),blocks=int(ids.sum()))
        result['events']=groups
    return result


def compare(root,aligned,table,g):
    support=fit(root,g,aligned)
    base=read(E/'wind-gauges.json')
    validation=[]
    calibration={}
    for year in (2018,2014,2015,2017,2021):
        a=source(root,year)
        assert content(a)==next(r['hash'] for r in base['trials'] if r['year']==year)
        x,w=samples(a,aligned,g)
        actual=np.stack([(a['speed'].reshape(len(x),-1)>=m).mean(1)for m in LEVELS],axis=1)
        k,d,f=support.query(x)
        gap,estimate,rec=decode(table,x)
        assert np.array_equal(k,rec)
        withheld=np.arange(len(x))>=36*OFF
        groups={}
        for i,name in enumerate(NAMES):
            ids=(k==i)&withheld
            if year==2018:
                calibration[name]=weighted(d[ids],w[ids])
            for suffix,mask in [('otherSector',ids),('all',k==i)]:
                groups[name+'_'+suffix]=summary(d,f,calibration[name],w*mask,gap,estimate,actual)
        validation.append(dict(year=year,groups=groups))
        print(aligned,year,[round(groups[h+'_all']['shareNear'],3) for h in NAMES],file=sys.stderr,flush=True)
    tag=dict(origin='matching' if aligned else 'archive',law=content(table),
             axes=support.description(),limits=calibration,checks=validation)
    return support,tag


def links(root,k0):
    base,tag,n,ids,slots,lines,full=receipts(root,k0)
    ref=next(v for v in read(E/'wind-lines.json')if v['i']==k0)
    assert all(v==ref[k]for k,v in tag.items())
    a=unpack(base/f"{tag['seed']}-conditional-series.npz")
    assert content(a)==tag['signatures']['conditional']
    speed=events(a)
    out=np.zeros((len(ids),36,3))
    for (rid,idx,mass,clock),tick in zip(lines,full,strict=True):
        share=mass/mass.sum()
        w=share[:,None]*tick[None,:]*(6/n)
        out[idx,:,0]+=w.reshape(len(idx),36,-1).sum(2)
        for j,m in enumerate(LEVELS):
            out[idx,:,j+1]+=(w*(speed[idx]>=round(m*10))).reshape(len(idx),36,-1).sum(2)
    seen=out.sum((0,1))
    result=ref['measures']['conditional']
    np.testing.assert_allclose(seen,[result[0]['openHours'],*[r['weightedHours']for r in result]],rtol=1.e-12)
    return out.reshape(-1,3),ref['sha']


def run(root):
    tables,g=check(root)
    tables=[get(root),tables['both']]
    pairs=[compare(root,k,t,g)for k,t in enumerate(tables)]
    p=Planet()
    actual=[]
    for i in PRIMARY:
        z=cases()[i][0][0][0]
        m,x,o,_,q,atm,_=bind(p,root,z)
        src=build(p,m,x,o,atm)
        h=next(v for v in read(E/'wind-gauges.json')['actual'] if v['seed']==m['seed'])
        assert h['climate']==content(dict(ctx=src))
        ctx=src.reshape(-1,len(FEATURE_NAMES))
        w,lines=links(root,i)
        response=[]
        for (sup,ref),table in zip(pairs,tables,strict=True):
            k,d,f=sup.query(ctx)
            gap,estimate,rec=decode(table,ctx)
            assert np.array_equal(k,rec) and np.all(k[w[:,0]>0]==0)
            groups={}
            for j,name in enumerate(NAMES):
                if (k==j).any():
                    groups[name]=summary(d,f,ref['limits'][name],(k==j).astype(float),gap,estimate)
            for j,name in enumerate(('open','strong','storm')):
                groups[name]=summary(d,f,ref['limits']['water'],w[:,j],gap,estimate)
            response.append(groups)
        print(m['seed'],[(round(r['water']['shareNear'],3),round(r['land']['shareNear'],3)) for r in response],
              file=sys.stderr,flush=True)
        actual.append(dict(seed=m['seed'],context=h['climate'],exposure=lines,arms=response))
    return dict(version=VERSION,features=[FEATURE_NAMES[k]for k in COLUMNS],quantiles=PERCENT,
         bases=[ref for sup,ref in pairs],actual=actual)


if __name__=='__main__':
    print(json.dumps(run(Path(sys.argv[1])),indent=1,allow_nan=False))
