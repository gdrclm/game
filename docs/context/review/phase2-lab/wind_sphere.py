"""Sample a conditional speed series in the native chart. No change to W4 or access."""
from pathlib import Path
import sys,json
import numpy as np
from route_state import load,cases,Planet,PRIMARY,bind,content,fingerprint,E,require,read
from surface_events import get,sample,spatial,signal,FEATURE_NAMES,WIDTH
from wind_material import decode_material,save,unpack
from wind_clock import YEAR,LEVELS,align,samples
from wind_native import build,law
from axis_routes import received

VERSION='lab-sphere-conditioned-series-1'


def take(t,x,noise,method):
    v=sample(t,x.reshape(-1,len(FEATURE_NAMES)),noise,method)
    bins=np.floor(v*10).astype(np.uint16)
    assert np.array_equal(v,(bins+.5)*.1)
    return bins.reshape(-1,YEAR)


def series(t,x,eta,method,chunk=1024):
    return np.concatenate([take(t,x[k:k+chunk],eta[k:k+chunk],method) for k in range(0,len(x),chunk)])


def pack(a,gaps):
    assert a.dtype==np.uint16 and a.shape[1]==YEAR and gaps.shape==(len(a),YEAR//WIDTH)
    keep=np.flatnonzero(a.ravel()>=round(10*LEVELS[0]))
    assert len(a.ravel())<2**31
    return dict(blockPeaks=a.reshape(len(a),-1,WIDTH).max(2),indices=keep.astype(np.int32),
        values=a.ravel()[keep],outside=gaps)


def events(a):
    peaks=a['blockPeaks']
    indices=a['indices']
    values=a['values']
    if (peaks.ndim!=2 or peaks.shape[1]!=YEAR//WIDTH or a['outside'].shape!=peaks.shape or
        indices.ndim!=1 or indices.dtype!=np.int32 or values.dtype!=np.uint16 or len(values)!=len(indices)
        or not (np.diff(indices)>0).all() or not ((indices>=0)&(indices<peaks.size*WIDTH)).all()
        or not (values>=round(10*LEVELS[0])).all()):
        raise ValueError('incompatible wind series')
    # A missing entry means below the measured event threshold. No subthreshold speed reconstructed.
    raw=np.full(peaks.size*WIDTH,-1,dtype=np.int16)
    raw[indices]=values
    high=peaks>=round(10*LEVELS[0])
    chk=raw.reshape(*peaks.shape,WIDTH).max(2)
    assert np.array_equal(chk>=0,high) and np.array_equal(peaks[high],chk[high])
    return raw.reshape(-1,YEAR)


def source(root,p,index):
    s=load(root,p,index)
    return measured(root,p,s)


def measured(root,p,s):
    item,stamp,check=s.source
    ((row,*_),_,ref)=item
    m,x,obs,_,tick,atlas,_=bind(p,root,row)
    require(fingerprint(m)==s.meta['origin'] and content(tick)==s.meta['clock']
            and m['steps']==s.n and m['seed']==s.s and len(m['streams'])==14,'stale climate owner')
    ctx=build(p,m,x,obs,atlas)
    sig=content(dict(ctx=ctx))
    require(stamp['context']==sig==ref['signature'] and stamp['wind']==ref['load']
            and check['source']==stamp['sha'] and np.array_equal(ctx[:,0,0,7]==0,s.t.liquid),'wrong weather context')
    return s,m,ctx


def run(root,p,index,t,prior):
    s,m,ctx=source(root,p,index)
    x=ctx.reshape(-1,len(FEATURE_NAMES))
    label,kind=decode_material(t,x)
    low,high=t['bands'][label].transpose(1,0,2)
    gap=(x<low)|(x>high)
    loose=(x<prior['low'])|(x>prior['high'])
    wet=s.t.liquid
    polar=np.abs(np.sin(p.lat))>=np.sin(np.deg2rad(66.56))
    coast=np.zeros(len(wet),bool)
    e=wet[p.i]!=wet[p.j]
    coast[p.i[e]]=True
    coast[p.j[e]]=True
    regions=dict(water=wet,coast=wet&coast,polar=wet&polar,land=~wet)
    cnt=len(x)//len(wet)
    outside=gap.any(1).reshape(len(wet),cnt)
    all_=loose.any(1).reshape(len(wet),cnt)
    sig=signal(t,x)
    del low,high
    print(s.s,sig,loose.sum(0),file=sys.stderr,flush=True)
    seed=m['streams']['macroGeographySeed']
    eta=spatial(seed,3,p.xyz,native=True)
    check=np.arange(len(wet)-1,-1,-277)
    assert np.array_equal(eta[check],spatial(seed,3,p.xyz[check],native=True))
    other=spatial(seed^1,3,p.xyz[check],native=True)
    assert not np.array_equal(eta[check],other)
    main=dict(version=VERSION,**s.meta,law=content(t),context=content(dict(ctx=ctx)),
        innovations=content(dict(eta=eta)),stream=seed,W=fingerprint(m['W']),streams=fingerprint(m['streams']),
        bands=sig,support=dict(blocks=len(x),limits=loose.sum(0).tolist(),n=int(all_.sum())),arms={})
    assert ctx.shape==(len(wet),4,9,len(FEATURE_NAMES))
    mask=align(s.calendar,s.n)
    for method in ('constant','conditional'):
        speed=series(t,ctx,eta,method)
        assert np.array_equal(speed[check],take(t,ctx[check],eta[check],method))
        assert not np.array_equal(speed[check],take(t,ctx[check],other,method))
        record=pack(speed,outside)
        marked=events(record)
        assert np.array_equal(speed>=round(10*LEVELS[0]),marked>=0)
        assert np.array_equal(speed[marked>=0],marked[marked>=0])
        path=s.base/f'{s.s}-{method}-series.npz'
        save(str(path),**record)
        assert content(record)==content(unpack(path))
        priorHits=speed.reshape(len(wet),cnt,WIDTH)>=round(10*LEVELS[0])
        rows={}
        for name,ids in regions.items():
            n=int(ids.sum())
            if not n:
                rows[name]=None
                continue
            row=dict(cells=n,blocks=cnt*n,off=int(outside[ids].sum()),beyond=int(all_[ids].sum()),
                offHits=int(priorHits[ids][outside[ids]].sum()),beyondHits=int(priorHits[ids][all_[ids]].sum()))
            v=(speed[ids]+.5)*.1
            row.update(levels=[samples(v,mask[ids],s.n,h) for h in LEVELS])
            rows[name]=row
        print(index,method,[(key,row['levels'][0]['episodes'],row['levels'][0]['openHours']) for key,row in rows.items() if row],file=sys.stderr,flush=True)
        main['arms'][method]=dict(signature=content(record),series=content(dict(bins=speed)),summary=rows)
    assert content(dict(ctx=ctx))==main['context'] and content(t)==main['law']
    return main


if __name__=='__main__':
    root=Path(sys.argv[1])
    t=get(root)
    prior=law(root)
    p=Planet()
    print(json.dumps([run(root,p,index,t,prior) for index in (list(map(int,sys.argv[2:])) or PRIMARY)],indent=1,allow_nan=False))
