"""Measured local voyages for geographical groups. No strategic selection or change of terrain."""
from pathlib import Path
import numpy as np
from types import SimpleNamespace
import sys,json
from local_water import geometry
from axis_routes import setup,load,trace,clock,Planet,PRIMARY,put
from axis_search import CalendarSearch
from axis_tests import exact
from tiles import symmetric
from route_state import content,N,unpack,require
from supply_search import unique_states,cover

VERSION='lab-island-lines-1'


class Sea(CalendarSearch):
    """The graph's endpoint aliases can only be used as endpoints of one voyage."""
    def __init__(self,graph,parent,active,start):
        super().__init__(graph,parent,active)
        self.start=start
        self.lower=np.zeros(len(parent))
        self.alias=int(parent[start])
        assert np.array_equal(parent[start:],np.arange(self.alias,active.shape[1]))
        assert (parent[:start]<self.alias).all()

    def restrict(self,src,dst,active):
        if min(src,dst)<self.start or src==dst or max(src,dst)>=len(self.parent):
            raise ValueError('not distinct terminals')
        mask=active.copy()
        mask[self.alias:]=False
        mask[self.parent[[src,dst]]]=True
        return mask

    def one(self,src,dst,mask):
        self.potential[dst]=self.lower
        return super().one(src,dst,self.restrict(src,dst,mask))


def support(s):
    t=s.t
    coastal=s.packet
    f=unpack(s.base/f'{s.s}-berths.npz')
    require(content(f)==coastal['bank'] and content(s.coast)==coastal['observation'],'changed port')
    assert coastal['labels'][5]=='dryCore'
    groups=dict(groups=coastal['groups'],links=coastal['scale'])
    wet=np.packbits(s.calendar&t.liquid,axis=1,bitorder='little')
    table,count,checks=geometry(s.p,wet,s.coast,f,s.coord,coastal,groups,[])
    for row in table:
        # Distinguish measured availability from downstream strategic selection.
        assert row.pop('macro')==[]
    return table,count,checks


def problem(st,table):
    s=st.s
    t=s.t
    marine=t.z<=0
    cells=t.parent
    assert np.array_equal(t.liquid[cells],marine)
    g=st.engine.graph
    # The virtual terminal collects all admissible landings of one body in one sea.
    # Split an actual toll-inclusive edge through its clock. No extra price or land shortcut.
    ports=sorted({(h['sea'],a) for h in table for a in h['members']})
    by={p:j for j,p in enumerate(ports)}
    owner=np.array([by.get((h,a),-1) for h,a in zip(t.oceanId,t.area,strict=True)])
    ready=((s.coast['signals']&32)>0)
    eligible=ready.any(1)[s.coast['link']]&(owner>=0)
    idx=np.flatnonzero(eligible)
    assert len(ports)>0 and len(idx)>0
    m=np.flatnonzero(marine)
    reverse=np.full(len(marine),-1,int)
    reverse[m]=np.arange(len(m))
    a,b=t.bank[idx],t.water[idx]
    assert np.all(~marine[a]&marine[b])
    amount=np.asarray(g[a,b]).ravel()
    assert np.all(amount>0)
    inside=marine[t.i]&marine[t.j]
    i,j=t.i[inside],t.j[inside]
    price=np.asarray(g[i,j]).ravel()
    assert np.all(price>0)
    gate=len(m)+np.arange(len(a))
    start=len(m)+len(a)
    links=s.coast['link'][idx]
    used=np.unique(links)
    active=np.column_stack((s.calendar,ready[used].T,np.ones((len(s.calendar),len(ports)),bool)))
    parent=np.r_[cells[m],N+np.searchsorted(used,links),N+len(used)+np.arange(len(ports))]
    arcs=symmetric(len(parent),np.r_[reverse[i],reverse[b],gate],np.r_[reverse[j],gate,start+owner[idx]],
        np.r_[price,amount/2,amount/2])
    arcs.sort_indices()
    states=unique_states(active)
    engine=Sea(arcs,parent,states.active,start)
    return SimpleNamespace(st=st,engine=engine,m=m,idx=idx,start=start,by={k:j+start for k,j in by.items()},
        states=states)


def check(p,u,v,candidate,d,lo):
    e=p.engine
    active=e.restrict(u,v,p.states.active[candidate])
    optimum=exact(e,u,v,active)
    assert (np.isinf(optimum) and np.isinf(d)) or np.isclose(optimum,d,rtol=1.e-12,atol=1.e-13)
    # Verify both directions; tie paths need not have the same endpoints on shore.
    other,reverse=e.one(v,u,p.states.active[candidate])
    assert np.isclose(other,d,rtol=1.e-12,atol=1.e-13)
    if np.isfinite(d):
        assert np.all(reverse[1:-1]<p.start) and lo<=d+1e-12


def pair(p,h,z,audit):
    sea=h['sea']
    u,v=[p.by[sea,z[k]] for k in ('a','b')]
    s,states=p.st.s,p.states
    n=s.n
    present=np.zeros(4*n,bool)
    for begin,end in z['core']['intervals']:
        present[begin:end]=True
    assert np.array_equal(present[states.first][states.index],present)
    solutions,seen,parts=cover(p.engine,states,u,[v],present[states.first,None])
    pathdata=[]
    use=seen[states.index]
    values=np.full(len(seen),np.inf)
    for j,(k,total,walk) in enumerate(solutions):
        assert k==0 and walk[0]==u and walk[-1]==v and len(walk)>=5
        a,b=p.idx[walk[[1,-2]]-len(p.m)]
        assert (walk[2:-2]<len(p.m)).all()
        inner=p.m[walk[2:-2]]
        assert inner[0]==s.t.water[a] and inner[-1]==s.t.water[b]
        nodes=np.r_[s.t.bank[a],inner,s.t.bank[b]]
        r=trace(p.st,nodes,total)
        physical=clock(s.calendar[:,np.unique(s.t.parent[nodes])].all(1),n)
        assert r['window']==physical and r['bodies']==[z['a'],z['b']] and r['landfall']==[a,b]
        assert len(r['legs'])==1 and r['legs'][0]['sea']==sea
        actual=(use==j)
        assert actual.any()
        assert np.all(s.coast['signals'][s.coast['link'][[a,b]]][:,actual]&32)
        values[seen==j]=total
        pathdata.append(dict(**r,use=clock(actual,n)))
    assert np.array_equal(np.isfinite(values)[states.index],present)
    count=0
    if audit:
        lo,_=p.engine.one(u,v,states.active.any(0))
        choices=set([0,len(seen)-1])
        for j in np.unique(seen):
            choices.add(int(np.flatnonzero(seen==j)[0]))
        for candidate in sorted(choices):
            check(p,u,v,candidate,values[candidate],lo)
            count+=1
    return dict(**z,choices=pathdata,subdivisions=int(parts),comparisons=count)


def analyze(s):
    table,distinct,controls=support(s)
    st=setup(s)
    p=problem(st,table)
    groups=[]
    tested=set()
    for h in table:
        rows=[]
        for z in h['pairs']:
            # One control per sea and extra checks for paths with a limited calendar.
            test=h['sea'] not in tested or ('short' not in tested and 0<z['core']['count']<4*s.n)
            item=pair(p,h,z,test)
            if test:
                tested.add(h['sea'])
                if 0<z['core']['count']<4*s.n:
                    tested.add('short')
            rows.append(item)
        groups.append(dict(**{k:v for k,v in h.items() if k!='pairs'},pairs=rows))
    pairs=[p for h in groups for p in h['pairs']]
    chosen=[q for m in pairs for q in m['choices']]
    require(sum(o['use']['steps']for o in chosen)==sum(z['core']['count']for z in pairs),'missing time')
    header=dict(**s.meta,version=VERSION,steps=s.n,prices=st.price['sha'],measurement=s.packet['observation'])
    raw=dict(**header,groups=groups)
    tag=put(s.base/f'{s.s}-group-lines.json',raw)
    summary=dict(groups=len(groups),pairs=len(pairs),choices=len(chosen),measured=sum(v['core']['count']for v in pairs),
        direct=sum(v['directUnion']['count']for v in pairs),empty=sum(not v['choices']for v in pairs),
        full=sum(v['core']['count']==4*s.n for v in pairs),several=sum(len(v['choices'])>1 for v in pairs),
        open=sum(v['sameSea']['count']for v in pairs),comparisons=sum(v['comparisons']for v in pairs),
        splits=sum(v['subdivisions']for v in pairs),checks=controls,states=distinct,searches=p.engine.calls)
    print(s.s,summary,file=sys.stderr,flush=True)
    return dict(**header,summary=summary,sha=tag)


if __name__=='__main__':
    out=Path(sys.argv[1])
    p=Planet()
    print(json.dumps([analyze(load(out,p,k))for k in (tuple(map(int,sys.argv[2:])) or PRIMARY)],indent=1,allow_nan=False))
