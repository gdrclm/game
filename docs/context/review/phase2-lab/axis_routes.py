"""Find physically addressed routes for the selected terminals and verify the whole used trajectory."""
from pathlib import Path
import sys,json
from itertools import combinations
from types import SimpleNamespace
import numpy as np
from route_state import Planet,load,E,read,PRIMARY,N,require,received,fingerprint
from axis_search import surfaces
from axis_reach import reach
from axis_tests import exact
from environment_join import put
from sphere import arc

VERSION='lab-interval-routes-1'


def setup(s):
    a,ends,engine,item,extra=surfaces(s)
    t=s.t
    contact=np.full(len(t.i),-1,dtype=np.int32)
    contact[extra>0]=np.arange(len(t.bank))
    sea=t.z<=0
    assert np.array_equal(contact>=0,sea[t.i]!=sea[t.j])
    pair=t.i.astype(np.int64)*len(sea)+t.j
    assert np.all(pair[1:]>pair[:-1])
    return SimpleNamespace(s=s,a=a,ends=ends,engine=engine,price=item,extra=extra,key=pair,
        contact=contact,packed=np.packbits(s.calendar.T,axis=1,bitorder='little'),density=np.asarray(a['movement']))


def clock(bits,n):
    q=np.asarray(bits,dtype=bool)
    assert q.shape==(4*n,)
    interior=np.diff(np.r_[0,q,0])
    spans=[(int(k),int(j)) for k,j in zip(np.flatnonzero(interior==1),np.flatnonzero(interior==-1),strict=True)]
    return dict(steps=int(q.sum()),quarters=q.reshape(4,n).sum(1).tolist(),longest=max((j-k for k,j in spans),default=0),
                windows=[list(x) for x in spans])


def window(st,path):
    s=st.s
    parents=np.unique(s.t.parent[path])
    return np.unpackbits(np.bitwise_and.reduce(st.packed[parents],axis=0),
                        count=len(s.calendar),bitorder='little').astype(bool)


def ids(st,path):
    x,y=path[:-1],path[1:]
    n=len(st.s.t.tokens)
    k=np.minimum(x,y).astype(np.int64)*n+np.maximum(x,y)
    chosen=np.searchsorted(st.key,k)
    if (chosen>=len(st.key)).any() or not np.array_equal(st.key[chosen],k):
        raise ValueError('non-physical path')
    return chosen


def trace(st,path,price,block=(),detail=True):
    s,a=st.s,st.a
    t=s.t
    cell=t.parent[path]
    if len(path)<2 or len(np.unique(path))!=len(path) or np.isin(cell,block).any():
        raise ValueError('loop, trivial path or blocked cell')
    edges=ids(st,path)
    dist=t.km[edges]
    assert np.allclose(dist,arc(t.xyz[path[:-1]],t.xyz[path[1:]])/1000.,rtol=1.e-13,atol=1.e-10)
    extra=st.extra[edges]
    f=dist*.5
    weights=np.r_[0.,f]+np.r_[f,0.]
    travel=weights@st.density[cell]/a['referenceKm']
    total=travel+extra.sum()
    require(np.isclose(total,price,atol=1.e-13,rtol=1.e-12),'price mismatch')
    sea=t.liquid[cell]
    actual=window(st,path)
    require(not sea[0] and not sea[-1] and actual.any(),'no aligned time or land')
    steps=np.flatnonzero(st.contact[edges]>=0)
    banks=st.contact[edges[steps]]
    links=s.coast['link'][banks]
    assert not len(steps)%2 and np.array_equal(steps,np.flatnonzero(sea[:-1]!=sea[1:]))
    assert np.array_equal(t.tokens[t.bank[banks]],t.tokens[path[steps+sea[steps]]])
    assert np.array_equal(t.tokens[t.water[banks]],t.tokens[path[steps+~sea[steps]]])
    assert np.array_equal(extra[steps],np.asarray(a['transfer'])[links])
    result=dict(total=float(price),km=float(dist.sum()),wetKm=float(weights[sea].sum()),
           priceDistance=float(travel),priceTransition=float(extra.sum()),landfall=banks.tolist(),
           profile=s.slots[banks].tolist(),steps=int(actual.sum()))
    if not detail:
        return result
    assert np.array_equal(actual,s.calendar[:,np.unique(cell)].all(1))
    faces=t.sea[cell]
    body=t.body[cell]
    legs=[]
    for start,stop in zip(steps[::2]+1,steps[1::2]+1,strict=True):
        ids0=cell[start:stop]
        assert (faces[start:stop]==faces[start]).all() and np.all(body[start:stop]<0)
        w=weights[start:stop]
        legs.append(dict(begin=int(start),end=int(stop),sea=int(faces[start]),km=float(w.sum()),
             cells=int(len(np.unique(ids0))),storm=float(w@s.storm[ids0]/w.sum()),
             peak=float(s.storm[ids0].max()),lengthPrice=float(w@st.density[ids0]/a['referenceKm'])))
    result.update(tokens=t.tokens[path].tolist(),passageAt=steps.tolist(),
        bodies=body[np.r_[0,steps[1::2]+1]].tolist(),legs=legs,window=clock(actual,s.n))
    return result


def route_id(k):
    return 'macro_route_'+str(k+1).zfill(3)


def scan(st,control):
    s,ends,engine=st.s,st.ends,st.engine
    p,t=s.p,s.t
    byTime=reach(p.i,p.j,t.liquid,t.parent[ends],s.calendar)
    records=[]
    missing=[]
    oracle=0
    reversal=[]
    compact=[]
    for i,j in combinations(range(len(ends)),2):
        mixed=(byTime[:,i,j]&1)>0
        direct=(byTime[:,i,j]&2)>0
        price,path=engine.solve(ends[i],ends[j])
        if control:
            check,rev=engine.solve(ends[j],ends[i])
            assert np.isclose(price,check,rtol=1.e-12,atol=1e-13)
            if path is not None and not np.array_equal(rev,path[::-1]):
                reversal.append([i,j])
        assert (path is not None)==bool(mixed.any())
        if path is None:
            missing.append([i,j])
            continue
        r=trace(st,path,price)
        now=window(st,path)
        assert (now<=mixed).all()
        if len(r['legs'])==1:
            assert (now<=direct).all()
        if not records or price>engine.potential[ends[j]][ends[i]]+1.e-12:
            # Independent graph with both directions of every blocked edge actually removed.
            t0=np.flatnonzero(now)[0]
            ref=exact(engine,ends[i],ends[j],s.calendar[t0])
            assert np.isclose(ref,price,atol=1e-13,rtol=1e-12)
            oracle+=1
        ref=engine.potential[ends[j]][ends[i]]
        assert price+1.e-12>=ref
        r.update(id=route_id(len(records)),pair=[i,j],reachable=clock(mixed,s.n),direct=clock(direct,s.n),
                 lower=float(ref))
        compact.append([r['id'],i,j,len(r['legs']),r['steps'],int(mixed.sum()),r['km'],r['total']])
        records.append(r)
    summary=dict(seed=s.s,i=s.meta['i'],version=VERSION,source=st.price['sha'],origin=s.meta['origin'],
        coordinates=s.meta['coordinates'],clock=s.meta['clock'],active=s.meta['active'],
        refKm=st.a['referenceKm'],ticks=len(s.calendar))
    pack=dict(**summary,terminals=st.a['ends'],routes=records,missing=missing)
    sha=put(s.base/f'{s.s}-routes.json',pack)
    report=dict(**summary,sha=sha,graph=len(t.tokens),edges=len(t.i),endpoints=len(ends),count=len(records),
        steps=[min(x['steps'] for x in records),max(x['steps'] for x in records)],missing=missing,
        interrupted=sum(x['steps']<len(s.calendar) for x in records),
        substitute=sum(x['reachable']['steps']>x['steps'] for x in records),
        transfer=sum(len(x['legs'])>1 for x in records),embarkations=sum(len(x['legs']) for x in records),
        partial=sum(len(x['legs']) and x['direct']['steps']<x['reachable']['steps'] for x in records),
        split=engine.partitions,reroutes=sum(x['lower']+1.e-12<x['total'] for x in records),
        oracle=oracle,reverse=control,otherOptimum=reversal,minimumKm=min(x['km'] for x in records),
        maximumKm=max(x['km'] for x in records),receipt=fingerprint(compact))
    print(s.s,report['count'],report['interrupted'],report['substitute'],report['transfer'],
          report['split'],report['oracle'],len(reversal),file=sys.stderr,flush=True)
    return report


def previous(st):
    s=st.s
    q=next(k for k in read(E/'axis-routes.json') if k['i']==s.meta['i'])
    r=received(s.base,s.s,'routes',q['sha'])
    require(r['version']==VERSION and r['source']==st.price['sha'] and r['terminals']==st.a['ends']
            and r['clock']==s.meta['clock'] and r['active']==s.meta['active'],'wrong itinerary')
    for x in r['routes']:
        i,j=x['pair']
        path=s.t.address(x['tokens'])
        assert path[0]==st.ends[i] and path[-1]==st.ends[j]
        recomputed=trace(st,path,x['total'])
        assert all(v==x[k] for k,v in recomputed.items())
    return r,q


if __name__=='__main__':
    p=Planet()
    out=Path(sys.argv[1])
    selected=list(map(int,sys.argv[2:])) or PRIMARY
    print(json.dumps([scan(setup(load(out,p,j)),j in (5,6)) for j in selected],indent=1,allow_nan=False))
