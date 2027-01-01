"""Measured wind exposure on immutable lanes and their strictly simultaneous windows."""
from pathlib import Path
import numpy as np
from scipy.sparse import csr_matrix
from base64 import b64decode
import sys,json
from wind_sphere import E,read,PRIMARY,events,content,unpack,LEVELS,VERSION as SKY
from wind_clock import align,overlaps,SLOTS,YEAR,WIDTH
from axis_routes import received,put,clock

VERSION='lab-line-event-overlap-1'


def aggregate(mask,n):
    if mask.ndim!=2 or len(mask)!=4*n or mask.dtype!=bool:
        raise ValueError('bad slot calendar')
    op=csr_matrix(overlaps(n).astype(np.int32))
    y=np.vstack([op@v for v in np.split(mask,4)]).T
    assert y.dtype==np.int32 and y.min()>=0 and y.max()<=n
    assert np.array_equal(y.sum(1),mask.sum(0)*SLOTS)
    return y


def measured(a,idx,mass,here,all_,n,l):
    # Units per slot equal n. An address occurring across multiple local steps counts once.
    data=a['bins'][idx]
    cover=data>=round(l*10)
    if (not len(idx) or len(np.unique(idx))!=len(idx) or (mass<=0).any() or
            not np.isfinite(mass).all() or here.shape!=data.shape or
            all_.shape!=(YEAR,) or not np.all((0<=all_)&(all_<=here)&(here<=n))):
        raise ValueError('unbound line support')
    share=mass/mass.sum()
    hit=cover.any(0)
    active=all_>0
    openHit=active&hit
    total=int(all_.sum())
    if not total:
        raise ValueError('closed lane')
    out=cover&np.repeat(a['outside'][idx],WIDTH,axis=1)
    km=share@cover
    def time(v):
        return float(np.sum(v)*6/n)
    full=max(data.max(0)[openHit],default=None)
    row=dict(level=l,slots=int(hit.sum()),stepUnits=total,openHours=time(all_),
        exposedHours=time(all_[hit]),shiftedHours=time(np.roll(all_,SLOTS)[hit]),
        weightedHours=time(km*all_),singleHours=time(share@(cover*here)),allHours=time(km*n),
        outsideHours=time((share@out)*all_),atRisk=time(all_[out.any(0)]),
        starts=int((hit&~np.r_[False,hit[:-1]]).sum()),peak=float((full+.5)*.1) if full is not None else None,
        maxExtent=float(km[active].max()),quarters=(all_.reshape(4,-1)@np.ones(SLOTS)*6/n).tolist(),
        exposure=(np.sum((all_*hit).reshape(4,-1),axis=1)*6/n).tolist())
    assert row['outsideHours']<=row['weightedHours']+1e-10
    assert row['weightedHours']<=row['singleHours']+1e-10 and row['singleHours']<=row['allHours']+1e-10
    assert row['weightedHours']<=row['exposedHours']+1e-10 and row['exposedHours']<=row['openHours']
    assert row['atRisk']<=row['exposedHours']
    assert (row['peak'] is None)==(row['exposedHours']==0)
    return row


def receipts(root,k):
    select=lambda file:next(v for v in read(E/(file+'.json')) if v['i']==k)
    stamp=select('wind-sphere')
    return measured_source(root,k,stamp,select('route-cells'),
        select('weather-source' if k in (5,6) else 'extended-weather'),read(E/'wind-material.json')['hash'])


def measured_source(root,k,stamp,proof,weather,law):
    assert stamp['version']==SKY and stamp['i']==k==proof['i'] and stamp['seed']==proof['seed']
    s=stamp['seed']
    base=root/stamp['mode']/'bound'
    get=lambda name,sha:received(base,s,name,sha)
    packet=get('cells',proof['sha'])
    lanes=get('lanes',packet['lanes'])
    routes=get('routes',lanes['routes'])
    assert stamp['active']==routes['active']==packet['calendar'] and stamp['channels']==packet['weather']
    assert stamp['clock']==routes['clock']==lanes['clock']==packet['chronology']
    assert stamp['origin']==packet['origin']==routes['origin']==lanes['origin']
    assert stamp['coordinates']==packet['coordinates']==lanes['coordinates']
    assert stamp['context']==weather['context'] and stamp['law']==law
    ticks=packet['ticks']
    table=np.array([np.frombuffer(b64decode(a,validate=True),dtype='u1') for a in packet['pages']])
    active=np.unpackbits(table,axis=1,count=ticks,bitorder='little').astype(bool)
    ids=np.array(packet['codes'])
    assert stamp['active']==content(dict(active=np.ascontiguousarray(active[ids].T)))
    n=ticks//4
    slots=aggregate(active.T,n)
    np.testing.assert_array_equal(slots,align(active.T,n))
    code=np.array(lanes['sign'])
    lines=[]
    for r,h in zip(routes['routes'],lanes['legs'],strict=True):
        assert r['id']==h['id']
        token=np.asarray(r['tokens'])
        parent=np.where(token<0,-1-token,token//64)
        selected=ids[parent]
        common=active[selected].all(0)
        assert clock(common,n)==r['window']
        mask=code[parent]==-1
        assert np.any(mask) and not mask[0] and not mask[-1]
        idx,j=np.unique(parent[mask],return_inverse=True)
        weights=np.bincount(j,weights=np.asarray(h['weights'])[mask])
        np.testing.assert_allclose(weights.sum(),r['wetKm'],atol=1.e-9,rtol=1.e-12)
        lines.append((r['id'],idx,weights,common))
    full=aggregate(np.stack([v[-1] for v in lines],axis=1),n)
    tag=dict(version=VERSION,i=k,seed=s,physical=stamp['origin'],calendar=stamp['active'],context=stamp['context'],
             source=proof['sha'],routes=lanes['routes'],law=stamp['law'],W=stamp['W'],streams=stamp['streams'],
             innovations=stamp['innovations'],signatures={k:v['signature'] for k,v in stamp['arms'].items()})
    return base,tag,n,ids,slots,lines,full


def record(root,k):
    return write(*receipts(root,k))


def write(base,tag,n,ids,slots,lines,full):
    k=tag['i']
    data={}
    result={}
    for arm,stamp in tag['signatures'].items():
        a=unpack(base/f"{tag['seed']}-{arm}-series.npz")
        assert stamp==content(a)
        a['bins']=events(a)
        rows=[]
        for (rid,idx,mass,live),clock0 in zip(lines,full,strict=True):
            params=(a,idx,mass,slots[ids[idx]],clock0,n)
            metrics=[measured(*params,v) for v in LEVELS]
            assert metrics[0]['exposedHours']>=metrics[1]['exposedHours']
            rows.append(dict(id=rid,cells=len(idx),km=float(mass.sum()),metrics=metrics))
        data[arm]=rows
        del a
        stats=[]
        for l in range(len(LEVELS)):
            q=[r['metrics'][l] for r in rows]
            stats.append(dict(active=sum(r['exposedHours']>0 for r in q),
                closed=sum(r['allHours']>0 and not r['exposedHours'] for r in q),
                partial=sum(r['singleHours']>r['weightedHours']+1e-9 for r in q),
                shifted=sum(abs(r['exposedHours']-r['shiftedHours'])>1e-9 for r in q),
                **{name:float(sum(r[name] for r in q)) for name in ['openHours','exposedHours','shiftedHours',
                'weightedHours','singleHours','allHours','outsideHours','atRisk']}))
        result[arm]=stats
        print(k,arm,stats[0],file=sys.stderr,flush=True)
    total=len(lines)
    changed=None if len(data)==1 else [sum(abs(a['metrics'][l]['exposedHours']-b['metrics'][l]['exposedHours'])>1e-9
        for a,b in zip(*data.values(),strict=True)) for l in range(len(LEVELS))]
    sha=put(base/f"{tag['seed']}-line-wind.json",dict(**tag,lines=data))
    return dict(**tag,sha=sha,changed=changed,total=total,measures=result)


if __name__=='__main__':
    root=Path(sys.argv[1])
    print(json.dumps([record(root,k) for k in (list(map(int,sys.argv[2:])) or PRIMARY)],indent=1,allow_nan=False))
