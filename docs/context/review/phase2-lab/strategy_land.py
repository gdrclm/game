"""All dry sectors of every actual mainland, including interiors without a marine terminal."""
from pathlib import Path
from itertools import combinations
import numpy as np
from scipy.sparse import csr_matrix
from scipy.sparse.csgraph import connected_components
import sys,json
from route_origins import surface_metrics,Planet,load,E,read,content,PRIMARY,put,N
from coast_physics import received

VERSION='lab-inland-observation-1'


def simultaneous(adj,states,segments,surface):
    pairs={}
    count=0
    codes,first,weights=np.unique(np.packbits(states[:,surface],axis=1),axis=0,
                                 return_counts=True,return_index=True)
    order=np.full(len(surface),-1)
    order[surface]=np.arange(surface.sum())
    src,dst=adj
    shared=surface[src]&surface[dst]
    a,b=order[src[shared]],order[dst[shared]]
    land=segments[surface]
    count=int(surface.sum())
    for k,n in zip(first,weights,strict=True):
        dry=states[k,surface]
        keep=dry[a]&dry[b]
        graph=csr_matrix((np.ones(int(keep.sum()),bool),(a[keep],b[keep])),shape=(count,count))
        _,label=connected_components(graph,directed=False)
        use=dry&(land>=0)
        # One or more dry addresses of each final sector must actually meet at this step.
        tags=np.unique((label[use].astype('int64')*N)+land[use])
        near=np.flatnonzero(tags[1:]//N==tags[:-1]//N)
        if not len(near):
            continue
        for c in np.unique(tags[near]//N):
            for i,j in combinations(tags[tags//N==c]%N,2):
                pairs.setdefault((int(i),int(j)),set()).add(int(k))
    multiplicity=dict(zip(first,weights,strict=True))
    return [(u,v,int(sum(multiplicity[i] for i in times)))for (u,v),times in sorted(pairs.items())],len(codes)


def controls():
    a=np.array([0,1,2,3])
    b=a+1
    v=np.array([[1,0,1,1,1],[1,1,1,0,1],[0,1,1,1,1],[1,1,1,1,1],[1,1,1,1,1]],bool)
    ids=np.array([0,-1,2,-1,4])
    result=simultaneous((a,b),v,ids,np.ones(len(ids),bool))[0]
    assert result==[(0,2,3),(0,4,2),(2,4,4)]
    # Two distinct components connect the same pair simultaneously. Count that time only once.
    linked=simultaneous((np.array([0,2]),np.array([1,3])),np.ones((2,4),bool),
                       np.array([0,1,0,1]),np.ones(4,bool))[0]
    assert linked==[(0,1,2)]
    return dict(split=result,oneClock=linked)


def analyze(s):
    t,p=s.t,s.p
    record=next(v for v in read(E/'route-origins.json')if v['i']==s.meta['i'])
    ref=received(s.base,s.s,'origins',record['sha'])
    assert all(ref[k]==v for k,v in s.meta.items())
    main=np.array(sorted(v['anchorCell'] for v in s.kin['continents']),int)
    assert np.array_equal(main,sorted(int(k)for k,v in ref['bodies'].items()if v['isMain']))
    surface=np.isin(t.body,main)
    assert surface.any() and not (surface&t.liquid).any()
    exposed=surface&t.clear
    ids=np.flatnonzero(exposed)
    scores,coast,barrier,ext=surface_metrics(s)
    assert np.isfinite(scores[ids]).all() and (scores[ids]>0).all() and (scores[ids]<=1).all()
    pairs,n=simultaneous((p.i,p.j),s.calendar,t.access,surface)
    origin={r['access']:r for r in ref['cores']}
    linked={}
    for u,v,h in pairs:
        assert 0<h<=s.n*4 and t.body[u]==t.body[v]
        linked.setdefault(u,[]).append(v)
        linked.setdefault(v,[]).append(u)
    sectors=[]
    more=0
    for h in np.unique(t.access[exposed]):
        a=int(h)
        cells=np.flatnonzero(t.access==a)
        assert a>=0 and a==cells[0] and exposed[cells].all() and (t.body[cells]==t.body[a]).all()
        group=sorted(linked.get(a,[]))
        row=dict(access=a,body=int(t.body[a]),cells=cells.tolist(),adjacent=group,
            outside=int(ext[cells].sum()),coast=float(coast[cells].mean()),
            passability=float(scores[cells].mean()),stress=float(s.stress[cells].mean()),
            barriers=int(barrier[cells].sum()),bank=a in origin)
        if a in origin:
            old=origin[a]
            assert all(old[k]==v for k,v in row.items()if k not in ('adjacent','bank'))
            assert set(old['adjacent'])<=set(group)
            more+=len(set(group)-set(old['adjacent']))
        else:
            assert not coast[cells].any()
        sectors.append(row)
    assert sum(len(v['cells'])for v in sectors)==len(ids)
    assert all(any(v['body']==k for v in sectors) for k in main)
    fields=dict(cells=ids.tolist(),scores=scores[ids].tolist(),coast=coast[ids].astype(int).tolist(),
        barrier=barrier[ids].astype(int).tolist(),flooded=np.flatnonzero(surface&~t.clear).tolist(),
        allCells=np.flatnonzero(surface).tolist())
    head=dict(**s.meta,version=VERSION,steps=s.n*4,main=main.tolist(),basis=record['sha'])
    packet=dict(**head,fields=fields,sectors=sectors,joint=pairs)
    sig=put(s.base/f'{s.s}-mainland.json',packet)
    stats=dict(total=int(surface.sum()),dry=len(ids),flooded=len(fields['flooded']),regions=len(sectors),
        measured=len(pairs),states=n,additionalDirected=more,interior=sum(not v['bank']for v in sectors),
        inlandCells=sum(len(v['cells'])for v in sectors if not v['bank']))
    print(s.s,stats,file=sys.stderr,flush=True)
    return dict(**head,sha=sig,stats=stats)


if __name__=='__main__':
    data=Path(sys.argv[1])
    p=Planet()
    print(json.dumps(dict(controls=controls(),worlds=[analyze(load(data,p,k))for k in
            (list(map(int,sys.argv[2:])) or PRIMARY)]),indent=1,allow_nan=False))
