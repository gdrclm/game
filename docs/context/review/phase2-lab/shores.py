"""Water-metric nearest shores. Does not read family, route, admission or weather labels."""
from dataclasses import dataclass
import numpy as np
from scipy.sparse.csgraph import dijkstra
from scipy.sparse import coo_matrix
from shore_source import N,arc,fingerprint


@dataclass
class Mesh:
    token:np.ndarray
    body:np.ndarray
    sea:np.ndarray
    i:np.ndarray
    j:np.ndarray
    km:np.ndarray

    def contacts(self):
        dry=self.body>=0
        if not (np.all(dry==(self.sea<0)) and np.all(self.km>0.) and np.isfinite(self.km).all()
                and np.all(self.i!=self.j) and len(np.unique(self.token))==len(self.token)):
            raise ValueError('invalid edge or address')
        cross=dry[self.i]!=dry[self.j]
        u,v=self.i[cross],self.j[cross]
        bank=np.where(dry[u],u,v)
        water=np.where(dry[u],v,u)
        keys=np.column_stack([self.token[bank],self.token[water]])
        if len(np.unique(keys,axis=0))!=len(bank):
            raise ValueError('duplicate shore')
        return bank,water,self.km[cross]

    def distance(self,mainland,*,endpoint=.5):
        if endpoint not in (.5,1.):
            raise ValueError('shore convention')
        bank,water,span=self.contacts()
        n=len(self.token)
        # One boundary vertex for each (sea,body). No label can bridge two seas.
        keys,which=np.unique(np.column_stack([self.sea[water],self.body[bank]]),axis=0,return_inverse=True)
        which=which.ravel()
        # Multiple banks at one water cell: select minimum, do not add parallel spans.
        order=np.lexsort((self.token[bank],span,water,which))
        tags=which[order].astype(np.int64)*n+water[order]
        use=order[np.r_[True,tags[1:]!=tags[:-1]]]
        sea=self.sea>=0
        ok=sea[self.i]&sea[self.j]
        a,b=self.i[ok],self.j[ok]
        if not np.all(self.sea[a]==self.sea[b]):
            raise ValueError('cross-sea edge')
        nodes=n+np.arange(len(keys))
        u=np.r_[a,n+which[use]]
        v=np.r_[b,water[use]]
        cost=np.r_[self.km[ok],span[use]*endpoint]
        count=n+len(nodes)
        def csr(a,b,c):
            result=coo_matrix((c,(a,b)),shape=(count,count)).tocsr()
            if result.nnz!=len(a):
                raise ValueError('duplicate graph edge')
            return result
        both=csr(np.r_[u,v],np.r_[v,u],np.r_[cost,cost])
        # Every frontier is a valid upper bound. Only use it to accelerate
        # exact searches, because tied/coincident wavefronts can hide peers.
        bound=np.full(count,np.inf)
        dist,_,nearest=dijkstra(both,indices=nodes,min_only=True,return_predecessors=True)
        mask=(nearest[u]!=nearest[v])&np.isfinite(dist[u])&np.isfinite(dist[v])
        candidate=dist[u[mask]]+dist[v[mask]]+cost[mask]
        for side in u,v:
            np.minimum.at(bound,nearest[side[mask]],candidate)
        del both
        # Directed: a boundary has outgoing edges only. No path may cross
        # another landmass (including a different shore of the same island).
        g=csr(np.r_[u,b],np.r_[v,a],np.r_[cost,self.km[ok]])
        origin={(int(which[i]),int(water[i])):i for i in use}
        results=[]
        for j,(basin,source) in enumerate(keys.tolist()):
            if source in mainland:
                continue
            targets=use[(self.sea[water[use]]==basin)&(which[use]!=j)]
            if not len(targets):
                continue
            top=bound[n+j]
            assert np.isfinite(top)
            # Roundoff allowance for the longest possible simple path.
            eps=np.finfo(float).eps*count*top
            d,pred=dijkstra(g,indices=n+j,return_predecessors=True,limit=top+eps)
            length=d[water[targets]]+endpoint*span[targets]
            low=length.min()
            assert np.isfinite(low) and 0.<low<=top+eps
            selected=targets[np.abs(length-low)<=np.spacing(low)*64]
            by={}
            for f in selected:
                t=int(self.body[bank[f]])
                if t not in by or (self.token[water[f]],self.token[bank[f]])<(self.token[water[by[t]]],self.token[bank[by[t]]]):
                    by[t]=int(f)
            for target,f in sorted(by.items()):
                path=[water[f]]
                while pred[path[-1]]!=n+j:
                    previous=pred[path[-1]]
                    if not (0<=previous<n and d[previous]<d[path[-1]]):
                        raise ValueError('invalid predecessor')
                    path.append(previous)
                path=path[::-1]
                start=origin[(j,int(path[0]))]
                assert np.all(self.sea[path]==basin)
                edges=np.array([bank[start],*path,bank[f]])
                km=endpoint*(span[start]+span[f])
                if len(path)>1:
                    delta=g[np.array(path[:-1]),np.array(path[1:])].A1
                    assert np.all(delta>0)
                    km+=float(delta.sum())
                assert np.isclose(km,low,atol=eps,rtol=0.)
                results.append(dict(sea=basin,a=source,b=target,km=float(km),path=self.token[edges].tolist()))
        return results


def grids(p,t):
    # Four corner pairs share two physical faces. They have one identical
    # centre-to-centre arc, as in tiles.assemble. Never merge flux faces.
    keys=np.unique(p.i.astype(np.int64)*N+p.j)
    a,b=np.divmod(keys,N)
    macro=Mesh(-1-np.arange(N),t.body,t.sea,a,b,arc(p.xyz[a],p.xyz[b])/1000)
    local=Mesh(t.tokens,t.body[t.parent],t.sea[t.parent],t.i,t.j,t.km)
    return local,macro


def connections(rows):
    return {(r['sea'],r['a'],r['b']) for r in rows}


def clusters(rows,mainland,*,mutual=False):
    edges=connections(rows)
    adj={}
    for h,a,b in sorted(edges):
        assert a not in mainland and a!=b
        if b in mainland or (mutual and (h,b,a) not in edges):
            continue
        adj.setdefault((h,a),set()).add(b)
        adj.setdefault((h,b),set()).add(a)
    out=[]
    seen=set()
    for sea,start in sorted(adj):
        if (sea,start) in seen:
            continue
        todo=[start]
        members=[]
        while todo:
            k=todo.pop()
            if (sea,k) in seen:
                continue
            seen.add((sea,k))
            members.append(k)
            todo.extend(sorted(adj[sea,k]))
        members.sort()
        assert len(members)>1
        out.append(dict(id='geo/'+str(sea)+'/'+fingerprint(members),sea=sea,members=members))
    return out


def overlaps(groups,identity):
    # This relation is downstream of both independently identified sets.
    family=[(r['id'],set(r['anchors'])) for k in ('A','B') for r in identity[k]]
    if len(set(k for k,_ in family))!=len(family):
        raise ValueError('duplicate family')
    def index(row):
        members=set(row['members'])
        return dict(group=row['id'],intersections=[dict(family=k,common=sorted(members&v),contained=v<=members)
                    for k,v in sorted(family) if v&members])
    return [index(row) for row in groups]


def compare(A,B):
    a,b=connections(A),connections(B)
    return dict(preserved=len(a&b),lost=len(a-b),gained=len(b-a),
        changedSources=len({(c,v) for c,v,_ in a^b}))
