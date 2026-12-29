"""Physical closures with frozen terrain, calendar and shoreline prices. No strategic labels upstream."""
from pathlib import Path
import sys,json
from collections import Counter
import numpy as np
from cut_clock import E,read,previous,setup,load,Planet,PRIMARY,put,require,clock,content,save,unpack,proposals,requests
from axis_routes import ids,window,trace,received
from axis_search import CalendarSearch
from axis_tests import exact
from route_origins import reach

VERSION='lab-detour-1'


def bound(st):
    s=st.s
    actual,rr=previous(st)
    row=next(k for k in read(E/'cut-clock.json') if k['i']==s.meta['i'])
    gate=received(s.base,s.s,'sill-clock',row['sha'])
    grid=unpack(s.base/f'{s.s}-sill-clock.npz')
    require(rr['sha']==gate['route'] and gate['support']==s.meta['bank'] and gate['clock']==s.meta['clock']
            and content(grid)==gate['tides'] and np.array_equal(grid['terminals'],requests(st,actual['routes'])),
            'broken route-clock link')
    survey=gate['sections']
    for x,y in zip(survey,proposals(s),strict=True):
        assert all(x[k]==v for k,v in y.items())
    frontier=reach(s)['maximal']
    return actual['routes'],survey,grid,frontier,row


def captured(grid,key,n,k):
    return np.unpackbits(grid[key][n,k],count=len(grid['masks']),bitorder='little').astype(bool)[grid['index']]


def sea(st,nav,grid,ticks,n,k,lo,hi,block,oracle=False):
    s,t=st.s,st.s.t
    times=captured(grid,'berths',n,k)
    mask=times[ticks]
    assert times.any()==mask.any()
    if lo==hi:
        if not mask.any():
            return None,None
        return dict(km=0.,steps=int(times.sum())),np.array([lo])
    km,path=nav.solve(lo,hi,block,eligible=mask)
    assert (path is not None)==mask.any()
    if path is None:
        return None,None
    cost=t.km[ids(st,path)].sum()
    assert np.isclose(cost,km,rtol=1.e-12) and np.all(t.z[path]<=0)
    actual=window(st,path)&times
    assert actual.any() and not np.isin(t.parent[path],block).any()
    if oracle:
        ref=exact(nav,lo,hi,s.calendar[np.flatnonzero(actual)[0]],block)
        assert np.isclose(ref,km,rtol=1.e-12,atol=1.e-10)
    return dict(km=km,steps=int(actual.sum())),path


class Archive:
    def __init__(self,t):
        self.t=t
        self.rows=[]
        self.bound=[0]
    def put(self,record,path):
        if record is not None:
            assert path is not None
            record['path']=len(self.rows)
            self.rows.append(self.t.tokens[path])
            self.bound.append(self.bound[-1]+len(path))
        return record
    def store(self,s):
        data=dict(tokens=np.concatenate(self.rows),start=np.asarray(self.bound))
        name=s.base/f'{s.s}-detours.npz'
        save(str(name),**data)
        assert content(unpack(name))==content(data)
        return content(data)


def scan(st,reverse):
    s=st.s
    t=s.t
    routes,sections,grid,ticks,receipt=bound(st)
    nav=CalendarSearch(t.seaNet,t.parent,s.calendar[ticks])
    fixed=[]
    end=[]
    bank=set()
    repo=Archive(t)
    checks=Counter()
    for k,x in enumerate(routes):
        a,b=t.water[x['landfall']]
        bank.update((a,b))
        path=t.address(x['tokens'])
        leg=x['legs'][0]
        part=path[leg['begin']:leg['end']]
        assert part[0]==a and part[-1]==b
        movement=float(t.km[ids(st,part)].sum())
        assert np.isclose(leg['km'],movement+t.coastDistance[x['landfall']].sum()*.5)
        base,trail=sea(st,nav,grid,ticks,0,k,a,b,[],not k)
        assert base and base['km']<=movement+1.e-8
        fixed.append(dict(id=x['id'],selectedKm=movement,shortest=repo.put(base,trail)))
        end.append((a,b))
        if movement-base['km']>1.e-8:
            checks['differentDistance']+=1
    changes=[]
    for index,q in enumerate(sections):
        if not q['hit']:
            continue
        block=q['block']
        removed=set(block)
        obstructed=[int(t.tokens[u]) for u in sorted(bank) if t.parent[u] in removed or
              set(t.parent[t.seaNet.indices[t.seaNet.indptr[u]:t.seaNet.indptr[u+1]]])<=removed]
        assert not q['removed'] or obstructed
        lines=[]
        for k in q['hit']:
            old=routes[k]
            i,j=old['pair']
            a,b=end[k]
            first=checks['seaOracles']==0
            detour,trail=sea(st,nav,grid,ticks,index+1,k,a,b,block,first)
            if detour is not None:
                if first: checks['seaOracles']+=1
                assert detour['km']>=fixed[k]['shortest']['km']-1.e-8
            src,dst=st.ends[[i,j]]
            price,path=st.engine.solve(src,dst,block)
            open_=captured(grid,'network',index+1,k)
            assert (path is not None)==open_.any()
            option=None
            if path is not None:
                option=trace(st,path,price,block,False)
                assert price>=old['total']-1.e-12
                feasible=window(st,path)
                assert (feasible<=open_).all()
                if checks['priceOracles']==0 or (q['cut'] and checks['splitOracles']==0):
                    ref=exact(st.engine,src,dst,s.calendar[np.flatnonzero(feasible)[0]],block)
                    assert np.isclose(ref,price,atol=1.e-13,rtol=1.e-12)
                    checks['priceOracles']+=1
                    checks['splitOracles']+=int(q['cut'])
                if reverse:
                    cost,other=st.engine.solve(dst,src,block)
                    assert np.isclose(cost,price,rtol=1.e-12,atol=1.e-13)
                    assert window(st,other).any()
                    checks['reverse']+=1
                checks['changedBerth']+=int(old['landfall']!=option['landfall'])
                checks['differentProfile']+=int(old['profile']!=option['profile'])
                checks['extraCost']+=int(price-old['total']>1.e-12)
                checks['extraTenthPercent']+=int(price-old['total']>=.001*old['total'])
                checks['extraKm']+=int(option['km']>old['km']+1.e-8)
                checks['shorter']+=int(option['km']<old['km']-1.e-8)
            else:
                checks['networkGone']+=1
            checks['observed']+=1
            checks['missingPort']+=int(k in q['removed'])
            checks['noFixed']+=int(detour is None and k not in q['removed'])
            lines.append(dict(k=k,fixed=repo.put(detour,trail),alternative=repo.put(option,path)))
        changes.append(dict(index=index,id=q['id'],obstructed=obstructed,variants=lines))
    archive=repo.store(s)
    tag=dict(seed=s.s,i=s.meta['i'],version=VERSION,clock=receipt['sha'],route=receipt['route'],tides=receipt['tides'],
        support=st.price['sha'],physical=s.meta['origin'],paths=archive)
    sha=put(s.base/f'{s.s}-detours.json',dict(**tag,fixed=fixed,changes=changes))
    checks.update(wetSearches=nav.calls,mixedSearches=st.engine.calls,splits=nav.partitions+st.engine.partitions)
    print(s.s,dict(checks),file=sys.stderr,flush=True)
    return dict(**tag,sha=sha,verified=dict(checks),n=len(changes))


if __name__=='__main__':
    out=Path(sys.argv[1])
    p=Planet()
    ids0=list(map(int,sys.argv[2:])) or PRIMARY
    print(json.dumps([scan(setup(load(out,p,k)),k in (5,6)) for k in ids0],allow_nan=False,indent=1))
