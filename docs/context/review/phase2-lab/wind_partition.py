"""Independent area and time accounting on unmodified spherical Phase 1 observations."""
from pathlib import Path
import numpy as np
import sys,json
from wind_addresses import (load,groups,confidence,key,verify,collect,partition,metrics,COLUMNS,INDEX,N)
from wind_addresses import E,read,PRIMARY,events,content,unpack,received,put,SETS,VERSION,LEVELS,WIDTH,YEAR
from wind_lines import receipts,measured,SLOTS
from wind_pulse import moved


def effect(before,after):
    a=metrics(before)
    b=metrics(after)
    common=np.isfinite(a)&np.isfinite(b)
    diff=np.where(common,b-a,0.)
    count=common.sum(0)
    changed=(np.abs(diff)>1.e-10).sum(0)
    mean=np.sum(abs(diff),0)/np.maximum(count,1)
    return dict(pairs=count.tolist(),changed=changed.tolist(),
        mean=[[float(v) if n else None for v,n in zip(row,m,strict=True)]for row,m in zip(mean,count,strict=True)],
        lost=(np.isfinite(a)&~np.isfinite(b)).sum(0).tolist(),
        added=(np.isfinite(b)&~np.isfinite(a)).sum(0).tolist())


def summarize(row,arms):
    sizes=np.array(row['cells'])
    annual=np.array(row['annual'])/sizes
    gap=np.array(row['outside'])
    proof=np.array(row['confidence'])
    q=arms[:,0]
    present=q[:,:,6]>0
    active=q[:,:,0]>0
    timed=q[:,:,2]>0
    assert np.all(timed<=active) and np.all(active<=present)
    rising=metrics(q)
    assert np.array_equal(np.isfinite(rising[:,:,1]),timed)
    assert np.array_equal(np.isfinite(rising[:,:,2]),active)
    assert np.all(np.isfinite(rising[:,:,0]))
    assert np.all((rising[np.isfinite(rising)]>=0)&(rising[np.isfinite(rising)]<=1))
    w4=[]
    for j in range(len(INDEX)):
        z=rising[:,j,0]
        if len(annual)<2 or annual.max()==annual.min() or z.max()==z.min():
            w4.append(None)
        else:
            w4.append(float(np.corrcoef(annual,z)[0,1]))
    def counts(a):
        return np.sum(a,0).tolist()
    samples=np.flatnonzero(active[:,3])
    return dict(n=len(sizes),area=int(sum(sizes)),terrestrial=sum(row['land']),outside=int(gap.sum()),
        population=counts(present),starts=counts(active),history=counts(timed),
        censoredOnly=counts(present&~active),repeat=counts(q[:,:,1]>0),
        onlyRepeated= counts((q[:,:,1]==q[:,:,2])&timed),
        thresholdScope=proof.sum(0).tolist(),within=counts(proof[:,:,5]>0),paired=counts(proof[:,:,2]>0),
        comparable=counts(proof[:,:,3]>0),pairs=counts(proof[:,:,4]>0),cellStarts=q[:,2:,0].sum(0).astype(int).tolist(),
        compareMemory=effect(q,arms[:,1]),compareOrdering=effect(q,arms[:,2]),correlation=w4,
        example=None if not len(samples) else dict(id=row['ids'][samples[0]],cells=row['cells'][samples[0]],
        raw=q[samples[0],3].tolist(),scope=proof[samples[0],1].tolist()))


def lines(root,meta,sky,p,a):
    base,tag,n,ids,slots,links,full=receipts(root,meta['i'])
    ref=key(read(E/'wind-lines.json'),meta['i'])
    src=received(base,meta['seed'],'line-wind',ref['sha'])
    assert all(src[k]==v==ref[k] for k,v in tag.items())
    assert meta['clock']==sky['clock'] and meta['innovations']==tag['innovations']
    archived=src['lines']['conditional']
    out=[]
    raw=events(a)
    for k,l in enumerate(LEVELS):
        threshold=round(l*10)
        before=[]
        for (rid,idx,weights,live),clock,q in zip(links,full,archived,strict=True):
            assert q['id']==rid and live.sum()*SLOTS==clock.sum() and len(np.unique(idx))==len(idx)
            data={'bins':raw,'outside':a['outside']}
            old=q['metrics'][k]
            assert measured(data,idx,weights,slots[ids[idx]],clock,n,l)==old
            speed=raw[idx]
            hits=speed>=threshold
            shifted=moved(speed)>=threshold
            supported=hits&~np.repeat(p['outside'][idx],WIDTH,axis=1)
            assert np.array_equal(hits.sum(1),p['conditional'][idx,2+k,6])
            assert np.array_equal(shifted.sum(1),hits.sum(1))
            eps=6/n
            observed=float(clock[hits.any(0)].sum()*eps)
            off=float(clock[shifted.any(0)].sum()*eps)
            certain=float(clock[supported.any(0)].sum()*eps)
            eligible=float(((weights/weights.sum())@(supported@clock.astype(float)))*eps)
            assert abs(observed-old['exposedHours'])<1e-8
            assert abs(eligible-(old['weightedHours']-old['outsideHours']))<1e-8
            assert 0<=eligible<=certain+1.e-8 and certain<=observed+1.e-8
            # A selected line can share a wind exposure with other lines. Sums are line-hours.
            before.append([observed,off,certain,eligible,old['weightedHours']])
        u=np.asarray(before)
        assert np.isclose(u[:,0].sum(),ref['measures']['conditional'][k]['exposedHours'])
        out.append(dict(lines=len(u),separateSums=u.sum(0).tolist(),active=(u>0).sum(0).tolist(),
            changed=int((abs(u[:,0]-u[:,1])>1.e-9).sum()),signature=content(dict(rows=u))))
    return dict(source=ref['sha'],slots=out)


def test(root,k):
    folder,meta,p,mesh,w,sky=load(root,k)
    speed=unpack(folder/f"{meta['seed']}-conditional-series.npz")
    assert content(speed)==sky['arms']['conditional']['signature']
    support=confidence(p,speed)
    travel=lines(root,meta,sky,p,speed)
    rows={}; stats={}
    for name in SETS:
        row,arms=groups(meta,p,mesh,w,support,name)
        rows[name]=row
        stats[name]=summarize(row,arms)
    assert stats['rock']['thresholdScope']==stats['climate']['thresholdScope']
    assert np.array_equal(stats['rock']['thresholdScope'],np.add(stats['sea']['thresholdScope'],stats['drainage']['thresholdScope']))
    assert stats['sea']['area']+stats['drainage']['area']==N and stats['rock']['area']==N==stats['climate']['area']
    sig=put(folder/f"{meta['seed']}-wind-regions.json",dict(**meta,regions=rows))
    print(k,stats['climate']['starts'],stats['climate']['paired'],travel['slots'][1]['active'],file=sys.stderr,flush=True)
    return dict(**meta,sha=sig,stats=stats,overlap=travel)


def controls(root):
    folder,meta,p,mesh,w,sky=load(root,5)
    frame=read(E/'wind-series-owner.json')
    ref=key(frame['worlds'],5)
    site=key(read(E/'site-resource.json'),5)
    checks=[]
    def reject(k,op):
        try:
            op()
        except (ValueError,AssertionError):
            checks.append(k)
            return
        raise AssertionError('missing refusal '+k)
    for k in ('clock','coordinates','W','streams','innovations','origin','signatures','context','law','stream'):
        reject(k,lambda:verify({**ref,k:'wrong'},site,frame,sky))
    reject('relabel',lambda:verify(ref,site,{**frame,'columns':list(reversed(COLUMNS))},sky))
    reject('earth',lambda:verify(ref,site,{**frame,'year':1460},sky))
    for k in SETS:
        reject(k,lambda:partition(meta,{**mesh,k:np.roll(mesh[k],1)},k,p['land']))
    ids=np.arange(3)
    v=np.ones((3,4,9))
    reject('missing',lambda:collect(ids,v,ids[1:]))
    reject('double',lambda:collect(ids,v,np.r_[ids,0]))
    # A quiet record has zero observed starts and undefined conditional ratios.
    from wind_pulse import measures
    a=measures(np.array([[0.]*YEAR,[0.]*(YEAR-1)+[25.],[25.]*YEAR]))
    v=metrics(a[:,3])
    assert np.array_equal(np.isfinite(v),[[1,0,0],[1,1,1],[1,0,0]])
    assert a[2,3,6]==YEAR and v[2,0]==0 and v[0,0]==0 and v[1,0]==1/(YEAR//2)
    return dict(refused=checks,finite=np.isfinite(v).tolist(),unbrokenHours=int(6*a[2,3,6]))


if __name__=='__main__':
    root=Path(sys.argv[1])
    print(json.dumps(dict(version=VERSION,controls=controls(root),
        worlds=[test(root,k)for k in (list(map(int,sys.argv[2:])) or PRIMARY)]),indent=1,allow_nan=False))
