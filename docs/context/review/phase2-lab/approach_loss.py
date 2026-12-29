"""A failed water approach at either landing. Compare reachable intervals and the new cheapest path."""
import json,sys
from pathlib import Path
import numpy as np
from axis_routes import setup,load,previous,trace,window,clock,ids,Planet,PRIMARY,E,read,received,put
from cut_clock import measure,requests,independent
from axis_tests import exact
from sphere import arc

VERSION='lab-real-lanes-1'


def support(st,routes):
    t,s=st.s.t,st.s
    on=t.liquid
    links=requests(st,routes)
    blocked=np.unique(links[:,3:5])
    _,steps,inv=np.unique(np.packbits(s.calendar,axis=1),return_index=True,return_inverse=True,axis=0)
    cuts=measure(s.p.neighbors,on,s.calendar[steps],links,blocked[:,None])
    result={}
    verified=0
    timed=0
    record=[]
    for j,x in enumerate(routes):
        src,dst=st.ends[x['pair']]
        full=cuts[inv.ravel(),0,j]&1>0
        assert clock(full,s.n)==x['reachable']
        rows=[]
        for wet in np.unique(links[j,3:5]):
            k=int(np.searchsorted(blocked,wet)+1)
            live=cuts[inv.ravel(),k,j]&1>0
            assert np.all(live<=full) and np.all(cuts[:,k,j]&8)
            price,path=st.engine.solve(src,dst,[wet])
            assert bool(live.any())==(path is not None)
            changed=None
            if path is not None:
                changed=trace(st,path,price,[wet],False)
                feasible=window(st,path)
                assert np.all(feasible<=live) and x['total']<=price+1.e-12
                assert changed['landfall']!=x['landfall']
                if not verified:
                    a=np.flatnonzero(feasible)[0]
                    check=exact(st.engine,src,dst,s.calendar[a],[wet])
                    assert np.isclose(check,price,atol=1.e-13,rtol=1.e-12)
                    assert np.array_equal(independent(s.p.neighbors,on,s.calendar[a],links,[wet]),cuts[inv.ravel()[a],k])
                    verified+=1
                changed['tokens']=t.tokens[path].tolist()
            rows.append(dict(water=int(wet),live=clock(live,s.n),alternative=changed))
            timed+=int(live.sum()<full.sum())
        record.append(rows)
    return record,dict(cells=len(blocked),trials=sum(map(len,record)),lostTime=timed,oracle=verified)


def movement(st,x):
    s,t=st.s,st.s.t
    path=t.address(x['tokens'])
    keys=ids(st,path)
    km=t.km[keys]
    assert np.allclose(km,arc(t.xyz[path[:-1]],t.xyz[path[1:]])/1000.,rtol=1.e-13,atol=1.e-10)
    m=t.parent[path]
    intervals=np.r_[0,km/2.]+np.r_[km/2.,0]
    travel=intervals*st.density[m]/st.a['referenceKm']
    toll=st.extra[keys]
    assert np.isclose(travel.sum()+toll.sum(),x['total'],atol=1.e-13,rtol=1.e-12)
    start,stop=x['legs'][0]['begin'],x['legs'][0]['end']
    assert len(x['legs'])==1 and stop<len(path)
    assert np.array_equal(np.flatnonzero(t.liquid[m]),np.arange(start,stop))
    length=[float(travel[:start].sum()),float(travel[start:stop].sum()),float(travel[stop:].sum())]
    assert np.isclose(length[1],x['legs'][0]['lengthPrice'])
    # Complete exposure support. No averaging of regions outside the traversed footprint.
    cells=m[start:stop]
    w=intervals[start:stop]
    season=s.seasonality[cells]
    assert np.all((season>=0)&(season<=1))
    mean=float(w@s.storm[cells]/w.sum())
    assert np.isclose(mean,x['legs'][0]['storm'])
    return dict(id=x['id'],movement=length,toll=toll[toll>0].tolist(),weights=intervals.tolist(),
        km=km.tolist(),season=float(w@season/w.sum()),mean=mean,peak=float(s.storm[cells].max()))


def scan(s):
    st=setup(s)
    r,rr=previous(st)
    q=next(x for x in read(E/'cut-records.json') if x['i']==s.meta['i'])
    check=received(s.base,s.s,'sills',q['sha'])
    assert check['receipts']['routes']==rr['sha'] and check['receipts']['prices']==st.price['sha']
    routes=r['routes']
    links,counts=support(st,routes)
    legs=[movement(st,q) for q in routes]
    u=s.t
    # Every mixed edge joins physical side neighbours. Include the order of the dry and wet cells.
    signature=np.where(u.liquid,-1,1)
    fine=np.bincount(u.parent)==64
    assert np.array_equal(signature,np.where(s.z>0,1,-1))
    assert np.array_equal(u.tokens>=0,fine[u.parent])
    assert np.all(np.isfinite(s.seasonality))
    meta=dict(seed=s.s,i=s.meta['i'],version=VERSION,clock=rr['clock'],cross=q['sha'],origin=rr['origin'],
        routes=rr['sha'],coordinates=rr['coordinates'],mesh=s.mesh,prices=rr['source'])
    data=dict(**meta,links=links,legs=legs,sign=signature.tolist(),fine=fine.tolist(),season=s.seasonality.tolist())
    sha=put(s.base/f'{s.s}-lanes.json',data)
    stats=dict(**counts,interrupted=sum(r['alternative'] is None for a in links for r in a),
        edges=sum(len(x['km']) for x in legs),fine=int(fine.sum()))
    print(s.s,stats,file=sys.stderr,flush=True)
    return dict(**meta,sha=sha,checks=stats)


if __name__=='__main__':
    root=Path(sys.argv[1])
    p=Planet()
    cases=list(map(int,sys.argv[2:])) or PRIMARY
    print(json.dumps([scan(load(root,p,k)) for k in cases],indent=1,allow_nan=False))
