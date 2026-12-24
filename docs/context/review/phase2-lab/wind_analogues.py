"""Conditional three-day blocks. Validation against unseen station-years, never write back into the physical state."""
from hashlib import sha256
import json
from pathlib import Path
import sys
import numpy as np
from marine_observations import STEP,DIR,GALE,STORM,fingerprint,load,usable,runs,relative

FEATURES=('airC','relativeLiquid','seaLevelHpa','prevailingVectorMps','sinLat','cosSeason','sinSeason')
TRAIN=('development','primary2020','primary2021','primary2024','additional2022','additional2024')
CHECK=('time','space','additional2023')
SLOTS=3*86400//STEP
SEC=SLOTS*STEP
W=30
VERSION='phase2-lab-synoptic-1'


def aggregate(t,d,year,lat,yearfile):
    step=int(np.median(np.diff(t)))
    if step!=STEP:
        return [],'hourly'
    ti=t-np.datetime64(f'{year}-01-01').astype('datetime64[s]').astype(int)
    it=ti//STEP
    whole=it<4*W*SLOTS
    day=it//SLOTS
    warm=usable(d)[-1]&whole
    wind=whole&np.isfinite(d['wind_spd'])
    complete=np.bincount(day[wind],minlength=W*4)==SLOTS
    speed=np.full(W*4*SLOTS,np.nan)
    speed[it[wind]]=d['wind_spd'][wind]
    speed=speed.reshape(W*4,SLOTS)
    if not warm.any():
        return [],'noLiquidSupport'
    az=np.deg2rad(np.where(d['wind_spd'][warm]>0,d['wind_dir'][warm],0))
    sp=d['wind_spd'][warm]
    measures=np.stack([d['air_temperature'][warm],
        relative(d['air_temperature'][warm],d['dewpt_temperature'][warm]),
        d['air_pressure'][warm],sp*np.cos(az),sp*np.sin(az)],1)
    count=np.bincount(day[warm],minlength=W*4)
    totals=np.stack([np.bincount(day[warm],weights=v,minlength=W*4) for v in measures.T],1)
    assert np.isfinite(totals).all()
    result=[]
    for j in np.nonzero(complete)[0]:
        season=int(j//W)
        other=np.arange(season*W,season*W+W)
        other=other[other!=j]
        assert not np.any(other==j)
        if not (count[other]>0).all():
            continue
        n=int(count[other].sum())
        a,h,p,north,east=totals[other].sum(0)/n
        x=[a,h,p,np.hypot(east,north),np.sin(np.deg2rad(lat)),(1,0,-1,0)[season],(0,1,0,-1)[season]]
        assert n>0 and np.isfinite(x).all() and np.isfinite(speed[j]).all()
        result.append((yearfile+'/'+str(j),x,speed[j],n))
    return result,'included' if result else 'noCompletePair'


def load_blocks(root,manifest,names):
    rows=[]
    report=[]
    for key in names:
        for record in manifest[key]:
            if 'sha256' not in record:
                report.append([record['name'],0,'unavailable'])
                continue
            t,d=load(root,record)
            r,why=aggregate(t,d,record['year'],record['lat'],record['name'])
            report.append([record['name'],len(r),why])
            rows.extend(r)
    rows.sort(key=lambda r:r[0])
    ids=[r[0] for r in rows]
    if len(set(ids))!=len(ids) or not ids:
        raise ValueError('duplicate or empty group')
    x=np.array([r[1] for r in rows])
    z=np.array([r[2] for r in rows])
    cover=np.array([r[3]/(SLOTS*(W-1)) for r in rows])
    return rows,ids,x,z,report,[float(cover.min()),float(cover.mean()),float(cover.max())]


def event_matrix(speed,threshold):
    # No event is joined across the resampling boundary.
    t=np.arange(SLOTS,dtype=np.int64)*STEP
    above=(speed>=threshold).sum(1)
    stats=np.zeros((len(speed),7))
    stats[:,0]=above>0
    stats[:,1]=above
    stats[:,6]=speed.max(1)
    for i in np.flatnonzero(above):
        info=runs(t,speed[i],np.ones(SLOTS,bool),threshold)
        stats[i,2:6]=info['onsets'],info['completed'],sum(info['slots']),sum(info['peaks'])
    return stats


def metrics(values):
    count,above,onsets,completed,slots,peaks,total=values.sum(0).tolist()
    n=len(values)
    return dict(blocks=n,withEvent=count,fraction=above/(n*SLOTS) if n else None,
        startsPerDay=onsets/(n*3) if n else None,complete=completed,
        meanHours=slots/(completed*6) if completed else None,meanPeak=peaks/completed if completed else None,
        blockPeak=total/n if n else None)


def addresses(seed,ids):
    if type(seed)!=int or not 0<=seed<2**32 or len(ids)!=len(set(ids)):
        raise ValueError('address')
    # Only a child of the existing physical namespace. No target labels or features.
    def part(key):
        raw=sha256(f'{seed}/macro.geography.weather/{VERSION}/{key}'.encode()).digest()
        return int.from_bytes(raw[:8],'big')>>11
    return np.array([part(key)*2.**-53 for key in ids])


def neighbours(x,q,limit,drop=()):
    if not np.isfinite(q).all():
        raise ValueError('nonfinite context')
    keep=[j for j in range(len(FEATURES)) if j not in drop]
    centre=x[:,keep].mean(0)
    sd=x[:,keep].std(0)
    assert (sd>0).all()
    base=(x[:,keep]-centre)/sd
    target=(q[:,keep]-centre)/sd
    # Stable ties by sorted source identifier.
    out=[]
    for i in range(0,len(q),64):
        block=target[i:i+64]
        dist=np.maximum(0,(block*block).sum(1)[:,None]+(base*base).sum(1)[None,:]-2*(block@base.T))
        out.append(np.argsort(dist,axis=1,kind='stable')[:,:limit])
    return np.vstack(out)


def evaluate(train,test,index,u):
    choices=index[np.arange(len(index)),(u*index.shape[1]).astype(int)]
    forecast=train[index].mean(1)
    predicted=forecast[:,0]
    target=test[:,0]
    def brier(p):
        return float(np.mean((p-target)**2))
    return dict(observed=metrics(test),expected=metrics(forecast),draw=metrics(train[choices]),
                brier=brier(predicted),unconditional=brier(train[:,0].mean()),
                predictedBlocks=int((predicted>0).sum()),missed=int((target*(predicted==0)).sum()))


def score(train,other,seed):
    _,ids,x,z,_,_=train
    _,target,q,y,report,cov=other
    assert set(ids).isdisjoint(target)
    assert {v.split('/')[0] for v in ids}.isdisjoint(v.split('/')[0] for v in target)
    k=int(np.ceil(np.sqrt(len(ids))))
    low,high=x.min(0),x.max(0)
    outside=(q<low)|(q>high)
    valid=~outside.any(1)
    limit=min(2*k,len(x))
    index=neighbours(x,q,limit)
    u=addresses(seed,target)
    assert np.array_equal(u,addresses(seed,target[::-1])[::-1])
    assert not np.array_equal(u,addresses(seed^1,target))
    selector=(u*k).astype(int)
    selected=index[np.arange(len(target)),selector]
    assert np.array_equal(selected,index[np.arange(len(target)),(addresses(seed,target)*k).astype(int)])
    history=fingerprint([ids[i] for i in selected])
    results={}
    outcomes=[(key,event_matrix(z,level),event_matrix(y,level)) for key,level in (('gale',GALE),('storm',STORM))]
    for key,train_y,test_y in outcomes:
        def check(mask,n):
            return evaluate(train_y,test_y[mask],index[mask,:n],u[mask]) if mask.any() else None
        results[key]=dict(all=check(np.ones(len(target),bool),k),inRange=check(valid,k),
            half=check(valid,max(1,k//2)),double=check(valid,limit))
    changes={}
    for feat,cols in (('temperature',[0]),('humidity',[1]),('pressure',[2]),('wind',[3]),('latitude',[4]),('season',[5,6])):
        no=neighbours(x,q,k,cols)
        alt=q.copy()
        if len(cols)==1:
            j=cols[0]
            alt[:,j]=low[j]+high[j]-alt[:,j]
        else:
            alt[:,cols]*=-1
        otherIndex=neighbours(x,alt,k)
        altered=otherIndex[np.arange(len(target)),selector]
        ctrl={}
        for key,train_y,test_y in outcomes:
            if not valid.any():
                continue
            match=valid
            probs=train_y[index[match,:k],0].mean(1)
            ctrl[key]=dict(brierWithout=evaluate(train_y,test_y[match],no[match],u[match])['brier'],
                forecastChanges=int((probs!=train_y[otherIndex[match],0].mean(1)).sum()),
                outcomeChanges=int((train_y[altered[match],0]!=train_y[selected[match],0]).sum()))
        changes[feat]=dict(differentDonors=int(((altered!=selected)&valid).sum()),effects=ctrl)
    return dict(blocks=len(q),supported=int(valid.sum()),outside=dict(zip(FEATURES,outside.sum(0).tolist())),
        features=fingerprint(q.tolist()),coverage=cov,sources=report,events=results,draw=history,interventions=changes)


def main(root,q):
    manifest={}
    for name in ('buoys','extra'):
        manifest.update(json.loads((DIR/'evidence'/f'{name}.json').read_text()))
    m=json.loads((q/'cosine-1'/'2027808484.json').read_text())
    assert len(m['streams'])==14
    seed=m['streams']['macroGeographySeed']
    train=load_blocks(root,manifest,TRAIN)
    x,z=train[2:4]
    development=dict(blocks=len(x),k=int(np.ceil(np.sqrt(len(x)))),ranges=np.stack([x.min(0),x.max(0)]).T.tolist(),
        features=fingerprint(x.tolist()),coverage=train[5],sources=train[4],
        events={name:metrics(event_matrix(z,level)) for name,level in [('gale',GALE),('storm',STORM)]})
    if '--development' in sys.argv:
        return development
    tests={n:score(train,load_blocks(root,manifest,[n]),seed) for n in CHECK}
    return dict(version=VERSION,source=seed,features=FEATURES,development=development,tests=tests)


if __name__=='__main__':
    print(json.dumps(main(*map(Path,sys.argv[1:3])),indent=1,allow_nan=False))
