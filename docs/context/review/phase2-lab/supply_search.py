"""Find and certify a cheapest simultaneous path to any active core at every time."""
from pathlib import Path
import numpy as np
from types import SimpleNamespace
import sys,json
from axis_routes import setup,load,previous,trace,window,clock,Planet,PRIMARY,E,read,received,put
from route_origins import reach
from axis_tests import exact

VERSION='lab-supply-time-1'


def unique_states(active):
    if active.ndim!=2 or active.dtype!=bool or not all(active.shape):
        raise ValueError('invalid activity table')
    a=np.packbits(active,axis=1)
    r=np.ascontiguousarray(a).view('V'+str(a.shape[1])).ravel()
    _,first,inv=np.unique(r,return_index=True,return_inverse=True)
    ids=inv.ravel()
    table=active[first]
    assert np.array_equal(table[ids],active)
    return SimpleNamespace(index=ids,first=first,active=table,bits=a[first],n=active.shape[1])


def cover(engine,states,src,goals,live):
    # For any subset of instants the graph on the union of active vertices
    # gives a lower bound. Keep it only for times witnessing the entire path.
    if not len(goals) or len(set(goals))!=len(goals) or not all(
            isinstance(u,(int,np.integer)) and 0<=u<len(engine.parent) for u in [src,*goals]):
        raise ValueError('invalid physical query')
    if live.shape!=(len(states.active),len(goals)) or live.dtype!=bool:
        raise ValueError('invalid reachability')
    start=np.flatnonzero(live.any(1))
    seen=np.full(len(live),-1,dtype=np.int32)
    parts=0
    witnesses=[]
    work=[start]
    while work:
        subset=work.pop()
        if not len(subset):
            continue
        union=np.unpackbits(np.bitwise_or.reduce(states.bits[subset],axis=0),count=states.n).astype(bool)
        best=None
        for k in np.flatnonzero(live[subset].any(0)):
            stop=goals[k]
            if stop==src:
                value,line=0.,np.array([src])
            else:
                value,line=engine.one(src,stop,union)
            if line is None:
                raise ValueError('reported reachability without a physical path')
            if best is None or (value,stop)<best[:2]:
                best=value,stop,line,k
        value,stop,line,k=best
        cells=np.unique(engine.parent[line])
        masks=states.active[np.ix_(subset,cells)]
        common=masks.all(1)
        if not common.any():
            n=masks.sum(0)
            cut=np.minimum(n,len(subset)-n).argmax()
            assert 0<n[cut]<len(subset)
            parts+=1
            work.extend((subset[masks[:,cut]],subset[~masks[:,cut]]))
            continue
        taking=subset[common]
        if not live[taking,k].all() or (seen[taking]>=0).any():
            raise ValueError('incompatible witness')
        seen[taking]=len(witnesses)
        witnesses.append((int(k),value,line))
        work.append(subset[~common])
    assert np.array_equal(seen>=0,live.any(1))
    return witnesses,seen,parts


def setup_scenario(s):
    st=setup(s)
    r=reach(s)
    receipt=next(q for q in read(E/'supply-keys.json') if q['i']==s.meta['i'])
    ref=received(s.base,s.s,'supply-keys',receipt['sha'])
    assert ref['prices']==st.price['sha'] and ref['reach']==st.a['reach']
    assert ref['origin']==s.meta['origin'] and ref['calendar']==s.meta['active']
    assert ref['main']==receipt['main'] and ref['main'] and len(s.deep)==ref['total']
    states=unique_states(s.calendar)
    shape=len(s.deep)
    pair=np.full((shape,shape),-1,int)
    j,h=np.triu_indices(shape,1)
    pair[j,h]=pair[h,j]=np.arange(len(j))
    # Decode only requested pairs, never fill in unknown times with a final mask.
    def live(k,goals):
        v=[]
        for a in goals:
            if k==a:
                m=s.calendar[:,s.ids[k]]
            else:
                m=np.unpackbits(r['mixed'][pair[k,a]],count=len(s.calendar),bitorder='little').astype(bool)
            assert np.array_equal(m[states.first][states.index],m)
            v.append(m[states.first])
        return np.stack(v,axis=1)
    return st,receipt,ref,states,live


def path_row(st,k,goal,path,cost,times):
    s,t=st.s,st.s.t
    assert path[0]==s.deep[k] and path[-1]==s.deep[goal]
    ok=window(st,path)
    assert np.all(ok[times])
    if len(path)==1:
        assert k==goal and cost==0
        row=dict(total=0.,km=0.,wetKm=0.,priceTransition=0.,priceDistance=0.,landfall=[],profile=[],
                 steps=int(ok.sum()))
    else:
        row=trace(st,path,cost,detail=False)
    return dict(**row,goal=int(goal),tokens=t.tokens[path].tolist(),use=clock(times,s.n))


def solve(problem,k,goals,restrict=None):
    st,_,ref,states,live=problem
    s=st.s
    expected=live(k,goals)
    if restrict is not None:
        assert restrict.shape==(len(s.calendar),)
        assert np.array_equal(restrict[states.first][states.index],restrict)
        expected=expected&restrict[states.first,None]
    results,labels,parts=cover(st.engine,states,s.deep[k],s.deep[goals],expected)
    use=labels[states.index]
    routes=[]
    amounts=np.full(len(s.calendar),np.inf)
    target=np.full(len(amounts),-1,int)
    for j,(d,cost,path) in enumerate(results):
        window_=use==j
        z=path_row(st,k,goals[d],path,cost,window_)
        amounts[window_]=cost
        target[window_]=goals[d]
        routes.append(z)
    assert np.array_equal(np.isfinite(amounts),expected.any(1)[states.index])
    return dict(k=k,token=int(s.t.tokens[s.deep[k]]),parts=parts,options=routes),amounts,target


def calculate(s):
    problem=setup_scenario(s)
    st,receipt,ref,states,live=problem
    main=ref['main']
    rows=[]
    prices=[]
    targets=[]
    for k in range(len(s.deep)):
        row,a,w=solve(problem,k,main)
        rows.append(row)
        prices.append(a)
        targets.append(w)
        if k%30==0:
            print(s.s,k,len(row['options']),st.engine.calls,st.engine.visited,file=sys.stderr,flush=True)
    prices=np.stack(prices)
    targets=np.stack(targets)
    quantity=np.isfinite(prices)
    any_=quantity.any(1)
    chosen=min(main)
    removed=[]
    lack=0
    replaced=0
    if len(main)>1:
        for k in np.flatnonzero((targets==chosen).any(1)):
            # An unaffected certified minimum stays a minimum on a smaller destination set.
            hit=targets[k]==chosen
            row,a,w=solve(problem,int(k),[i for i in main if i!=chosen],hit)
            assert not (w==chosen).any() and np.all(a[hit]+1.e-12>=prices[k,hit])
            lack+=int(np.sum(hit&~np.isfinite(a)))
            replaced+=int(np.sum(hit&np.isfinite(a)))
            removed.append(row)
    ok=quantity&~np.isin(np.arange(len(rows)),main)[:,None]
    sample=np.unique([np.argmax(np.where(ok,prices,0.)),np.argmax(ok)])
    exactTrials=[]
    for j in sample:
        k,h=map(int,np.unravel_index(j,prices.shape))
        if not ok[k,h]:
            continue
        a=min(exact(st.engine,s.deep[k],s.deep[t],s.calendar[h]) for t in main)
        np.testing.assert_allclose(a,prices[k,h],rtol=1.e-12,atol=1.e-13)
        exactTrials.append([k,h,float(a)])
    peak=float(prices[quantity].max())
    denom=max(1.,peak)
    obs=np.where(quantity,prices/denom,1.)
    best=obs.min(1)
    actual=obs.mean(1)
    assert (actual+1.e-12>=best).all() and (actual<=1.).all()
    multi=np.array([len(row['options']) for row in rows])
    summary=dict(anchors=len(main),centers=len(rows),times=len(s.calendar),states=len(states.active),
         selected=int((targets==chosen).sum()),lost=lack if removed else None,replaced=replaced if removed else None,
         present=int(any_.sum()),always=int(quantity.all(1).sum()),never=int((~any_).sum()),
         unserved=int((~quantity).sum()),inactive=int((~s.calendar[:,s.ids]).sum()),
         seasonal=int((actual>best+1.e-12).sum()),variable=int((multi>1).sum()),highest=int(multi.max()),
         switches=sum(len(np.unique(a[a>=0]))>1 for a in targets),paths=int(multi.sum()),
         split=sum(row['parts'] for row in rows),calls=st.engine.calls,visits=st.engine.visited,checks=exactTrials,
         maximum=peak,mean=float(actual.mean()),best=float(best.mean()),instant=float(obs[:,-1].mean()))
    tag=dict(version=VERSION,seed=s.s,i=s.meta['i'],origin=s.meta['origin'],calendar=s.meta['active'],
        anchors=receipt['sha'],costs=st.price['sha'],reach=ref['reach'])
    packet=dict(**tag,goals=main,primary=rows,withdrawal=chosen,changes=removed,denominator=denom)
    sha=put(s.base/f'{s.s}-supply.json',packet)
    print(s.s,summary,file=sys.stderr,flush=True)
    return dict(**tag,sha=sha,summary=summary)


if __name__=='__main__':
    root=Path(sys.argv[1])
    p=Planet()
    cases=list(map(int,sys.argv[2:])) or PRIMARY
    print(json.dumps([calculate(load(root,p,j)) for j in cases],indent=1,allow_nan=False))
