"""WX-1. Bound the evidence for interruptions on the actual simultaneous trace.
No calendar, admission rule or generated event is changed. Durations use integer units.
"""
from pathlib import Path
import argparse
import json
import numpy as np
from root_detail import Detail

NAMES=('insideOnly','both','outsideOnly','clearAllInside','clearOutsideUnknown')
SLOTS=1440
WIDTH=40


def hits(bins,outside,threshold):
    if (bins.ndim!=2 or len(bins)==0 or bins.dtype.kind!='i' or threshold not in (172,245)
        or outside.shape!=bins.shape or outside.dtype!=bool or (bins< -1).any()
        or ((bins>=0)&(bins<172)).any()):
        raise ValueError('unsupported event reading')
    observed=bins>=threshold
    inside=(observed&~outside).any(0)
    off=(observed&outside).any(0)
    exposed=observed.any(0)
    unknown=outside.any(0)
    parts=(inside&~off,inside&off,~inside&off,~exposed&~unknown,~exposed&unknown)
    assert np.all(np.sum(parts,axis=0)==1)
    return parts


def runs(flag):
    diff=np.diff(np.r_[0,np.asarray(flag,dtype=np.int8),0])
    a,b=np.nonzero(diff==1)[0],np.nonzero(diff==-1)[0]
    return dict(count=len(a),longest=int((b-a).max(initial=0)),duration=int((b-a).sum()),
                runs=np.column_stack((a,b)).tolist())


def account(opened,events,scope,level):
    if (opened.ndim!=1 or not len(opened) or opened.dtype!=bool or len(opened)%4
        or events.ndim!=2 or events.shape[1]!=SLOTS):
        raise ValueError('wrong timeline')
    n=len(opened)//4
    parts=hits(events,scope,level)
    direct=np.repeat(opened,SLOTS//4)
    if not direct.any():
        raise ValueError('no opening to audit')
    insideOnly,both,outsideOnly,clear,uncertain=parts
    dt=direct.reshape(SLOTS,n).sum(1)
    durations={k:int(dt[a].sum()) for k,a in zip(NAMES,parts,strict=True)}
    assert sum(durations.values())==direct.sum()
    # Extreme combinations conditional only on complete in-envelope readings. Never feed into the engine.
    limited=runs(direct&np.repeat(clear,n))
    observed=runs(direct&np.repeat(clear|uncertain,n))
    possible=runs(direct&np.repeat(~(insideOnly|both),n))
    for k in ('duration','longest'):
        assert limited[k]<=observed[k]<=possible[k]
    return durations,limited,observed,possible,np.flatnonzero(insideOnly|both|outsideOnly).tolist()


def verify():
    events=np.full((2,SLOTS),-1,dtype=np.int16)
    events[:,0]=245
    events[0,1]=172
    events[1,2]=244
    events[0,4]=245
    off=np.zeros_like(events,dtype=bool)
    off[1,:4]=True
    open_=np.ones(4*659,bool)
    q,b,y,x,slots=account(open_,events,off,172)
    assert slots==[0,1,2,4] and q['both']==659 and q['insideOnly']==1318 and q['outsideOnly']==659
    assert q['clearOutsideUnknown']==659 and y['count']==2
    assert x['duration']-y['duration']==y['duration']-b['duration']==659
    blocked=open_.copy()
    blocked[:16]=False
    m,*_=account(blocked,events,off,172)
    assert not sum(m[k] for k in NAMES[:3])
    assert all(np.array_equal(a,b) for a,b in zip(hits(events,off,172),hits(events[::-1],off[::-1],172)))
    assert account(open_,events,off,245)[-1]==[0,4]
    # Changing the calibration label alone must never change observed timing.
    assert account(open_,events,~off,172)[2]==y
    assert account(open_,events,off,172)[2]==y
    bad=[(open_[:-1],events,off,172),(open_,events[:,1:],off,172),(open_,events,off[:1],172),
         (open_,events[:0],off[:0],172),(open_,events,off,0),(~open_,events,off,172)]
    for args in bad:
        try:
            account(*args)
        except ValueError:
            continue
        raise AssertionError('bad input accepted')
    return dict(negative=len(bad),simultaneous=True,closed=True,threshold=True,
                permutation=True,sameEventsDifferentScope=True)


def rounded(x):
    return int(np.floor(x*1.e6+.5))/1.e6


def extract(d):
    sky=d.forecast
    proof=d.read('nav-clock')
    n=d.n
    lanes=dict(d.places['lanes'])
    if (proof['seed']!=d.seed or proof['ticks']!=n*4 or proof['slots']!=1440
         or proof['levels']!=[17.2,24.5] or len(lanes)!=len(proof['records'])):
        raise ValueError('route and weather time disagree')
    rows={}
    values=np.full((32768,SLOTS),-1,dtype=np.int16)
    values.ravel()[sky['indices']]=sky['values']
    horizon=SLOTS*n
    for i,rec in enumerate(proof['records']):
        rid=rec['id']
        assert rid not in rows
        cells=np.unique([d.grid.decode(t)[0]for t in lanes[rid]])
        sea=cells[d.mesh['sea'][cells]>=0]
        assert np.array_equal(sea,rec['marine'])
        direct=np.bitwise_and.reduce(np.array([np.frombuffer(d.active(int(k)),np.uint8)for k in cells]),axis=0)
        opened=np.unpackbits(direct,bitorder='little',count=n*4).astype(bool)
        detail=d.by_profile['macroRoutes:'+rid]
        window=detail['laneWindows']
        tag='macroRoutes:'+rid
        lookup=d.wind_scope([tag])['byRoute'][tag]
        assert window['year']==horizon
        assert lookup['outsideBlocks']==np.flatnonzero(sky['outside'][sea].any(0)).tolist()
        assert window['direct']['duration']==int(opened.sum())*360
        assert rounded(1-window['direct']['duration']/horizon)==detail['blockedIntervalFrequency']
        events=values[sea]
        scope=np.repeat(sky['outside'][sea],WIDTH,axis=1)
        result=dict(direct=int(opened.sum())*360,addresses=len(sea))
        for j,(k,limit) in enumerate((('strong',172),('storm',245))):
            parts,low,seen,high,slots=account(opened,events,scope,limit)
            assert slots==rec['hits'][j]
            truth=hits(events,scope,limit)
            assert lookup[k]=={key:np.flatnonzero(mask).tolist() for key,mask in zip(NAMES[:3],truth[:3],strict=True)}
            assert all(seen[a]==window[k]['usable'][a] for a in seen)
            assert all(low[a]==window['envelope']['below'+k.title()+'InScope'][a] for a in low)
            if k=='strong':
                assert rounded(seen['duration']/horizon)==detail['navigationWindowReliability']
                assert rounded(seen['longest']/horizon)==detail['safeRouteIntervalStrength']
            result[k]=dict(**parts,
                duration=[x['duration'] for x in (low,seen,high)],
                longest=[x['longest'] for x in (low,seen,high)])
        rows[rid]=result
    names=[k for k in d.pointers if k.startswith('climateBands:')]
    linkage=d.wind_scope(names)['predictabilityRoutes']
    for name in names:
        wanted=sorted({n for k in np.flatnonzero(d.mesh['climate']==int(name.split('_')[-1]))
                         for n in d.by_cell[k] if n.startswith('macroRoutes:')})
        assert linkage[name]==wanted
    totals={}
    for k in ('strong','storm'):
        col=[v[k]for v in rows.values()]
        hours={key:sum(x[key]for x in col)*6/n for key in NAMES}
        totals[k]=dict(hours=hours,inside=sum(v['insideOnly']+v['both']>0 for v in col),
            outsideOnly=sum(v['outsideOnly']>0 for v in col),both=sum(v['both']>0 for v in col),
            exclusivelyOutside=sum(v['outsideOnly']>0 and not (v['insideOnly']+v['both']) for v in col))
        for signal in ('longest','duration'):
            a=np.array([v[signal] for v in col])
            totals[k][signal]=dict(means=(a/horizon).mean(0).tolist(),
                upperAffected=int((a[:,1]!=a[:,2]).sum()),lowerAffected=int((a[:,1]!=a[:,0]).sum()),
                widest=max(rows,key=lambda rid:rows[rid][k][signal][2]-rows[rid][k][signal][1]))
    return dict(root=d.prefix,pin=d.pin,unitsPerYear=horizon,unitsPerSlot=n,
            order=['allOutsideAtOrAbove','observed','allOutsideBelow'],checks=verify(),
            totals=totals,lines=rows,bands={k.split(':')[1]:[v.split(':')[1] for v in ids]
                                            for k,ids in linkage.items() if ids})


if __name__=='__main__':
    args=argparse.ArgumentParser(description=__doc__)
    args.add_argument('out',type=Path)
    args.add_argument('--pin',required=True)
    opt=args.parse_args()
    print(json.dumps(extract(Detail(opt.out,opt.pin)),indent=1,allow_nan=False))
