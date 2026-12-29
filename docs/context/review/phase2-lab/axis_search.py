"""Minimum over simultaneous states. A union supplies a lower bound, never a crossing."""
from functools import lru_cache
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
import ctypes as ct
import numpy as np
from scipy.sparse.csgraph import dijkstra
from tiles import symmetric
from route_state import E,read,received,require,N
from route_origins import reach
from sphere import R


@lru_cache(None)
def kernel():
    with TemporaryDirectory() as d:
        name=Path(d)/'price.so'
        subprocess.run(['c++','-std=c++17','-Wall','-Wextra','-Werror','-fPIC','-O3','-shared',
                        str(Path(__file__).with_suffix('.cpp')),'-o',str(name)],check=True)
        call=ct.CDLL(str(name)).priced_path
    i,b,f=[np.ctypeslib.ndpointer(np.dtype(k),flags=('C_CONTIGUOUS','ALIGNED')) for k in ('i4','u1','f8')]
    call.argtypes=[ct.c_int,i,i,f,i,b,f,ct.c_int,ct.c_int,f,i,i,f,i]
    call.restype=ct.c_int
    return call


def vec(a,n,kind):
    if not isinstance(a,np.ndarray) or a.dtype.kind not in kind or a.shape!=(n,):
        raise ValueError('wrong array')


def cost_graph(parent,i,j,km,density,extra,ref):
    n=len(parent)
    vec(parent,n,'iu')
    if not np.isfinite(ref) or ref<=0 or not len(density):
        raise ValueError('wrong scale')
    vec(density,len(density),'f')
    for a in (i,j):
        vec(a,len(km),'iu')
        if np.any((a<0)|(a>=n)):
            raise ValueError('unknown address')
    for a in (km,extra):
        vec(a,len(i),'f')
    if (np.any((parent<0)|(parent>=len(density))) or np.any(density<=0) or np.any(km<=0)
            or np.any(extra<0) or not np.isfinite(density).all()):
        raise ValueError('invalid contributor')
    movement=km/ref*(density[parent[i]]+density[parent[j]])*.5
    g=symmetric(n,i,j,movement+extra)
    g.sort_indices()
    return g


class CalendarSearch:
    def __init__(self,graph,parent,front):
        n=graph.shape[0]
        vec(parent,n,'iu')
        if (n>=2**31 or graph.shape!=(n,n) or graph.nnz>=2**31 or
                not graph.has_canonical_format or graph.indptr.shape!=(n+1,) or graph.indptr[-1]!=graph.nnz or
                np.any((graph.indices<0)|(graph.indices>=n)) or not np.all(graph.data>0) or
                not np.isfinite(graph.data).all() or (graph!=graph.T).nnz or
                front.dtype!=bool or front.ndim!=2 or not len(front) or
                np.any((parent<0)|(parent>=front.shape[1]))):
            raise ValueError('invalid graph or calendar')
        self.graph,self.parent,self.front=graph,np.ascontiguousarray(parent,np.int32),front
        self.workspace=(np.empty(n),np.empty(n,np.int32),np.empty(n,np.int32))
        self.potential={}
        self.calls=self.visited=0
        self.partitions=self.proofs=0

    def one(self,src,dst,mask):
        vec(mask,self.front.shape[1],'b')
        if (not all(isinstance(k,(int,np.integer)) and 0<=k<len(self.parent) for k in (src,dst))
                or src==dst):
            raise ValueError('invalid terminal')
        g=self.graph
        if dst not in self.potential:
            self.potential[dst]=dijkstra(g,indices=dst)
        total,visited=np.zeros(1),np.zeros(1,np.int32)
        n=kernel()(len(self.parent),g.indptr,g.indices,g.data,self.parent,np.ascontiguousarray(mask,np.uint8),
                self.potential[dst],src,dst,*self.workspace,total,visited)
        if n<0:
            raise ValueError('search error',n)
        self.calls+=1
        self.visited+=int(visited[0])
        if not n:
            return np.inf,None
        path=self.workspace[2][n-1::-1].copy()
        assert path[0]==src and path[-1]==dst and np.all(mask[self.parent[path]])
        return float(total[0]),path

    def solve(self,src,dst,block=(),eligible=None):
        parent,active=self.parent,self.front
        if src==dst or not all(isinstance(j,(int,np.integer)) and 0<=j<len(parent) for j in (src,dst)):
            raise ValueError("invalid endpoints")
        ok=np.ones(active.shape[1],bool)
        if len(block):
            raw=np.asarray(block)
            vec(raw,len(raw),'iu')
            if np.any((raw<0)|(raw>=len(ok))):
                raise ValueError('invalid closure')
            ok[raw]=False
        work=[active[:,parent[src]]&active[:,parent[dst]]]
        if eligible is not None:
            vec(eligible,len(active),"b")
            work[0] &= eligible
        best=np.inf
        path=None
        while work:
            candidates=work.pop()
            if not candidates.any():
                continue
            usable=active[candidates]
            price,route=self.one(src,dst,usable.any(0)&ok)
            if price>=best:
                continue
            origins=np.unique(parent[route])
            intersect=usable[:,origins]
            if intersect.all(1).any():
                best,path=price,route
                self.proofs+=1
                continue
            # At least one obstruction varies. Split the *same* possible times into disjoint subsets.
            # Ties prefer the smallest physical cell. Each child will check a new union lower bound.
            counts=intersect.sum(0)
            cell=origins[np.minimum(counts,len(usable)-counts).argmax()]
            m=active[:,cell]
            assert (candidates&m).any() and (candidates&~m).any()
            self.partitions+=1
            work.extend((candidates&~m,candidates&m))
        return best,path


def surfaces(s):
    p,t=s.p,s.t
    row=next(k for k in read(E/'axis-price.json') if k['i']==s.meta['i'])
    seal=next(k for k in read(E/'route-origins.json') if k['i']==s.meta['i'])
    a=received(s.base,s.s,'prices',row['sha'])
    u=received(s.base,s.s,'origins',seal['sha'])
    require(a['version']=='lab-route-price-1' and a['source']==seal['sha'] and
            a['pressure']==s.meta['pressure'] and a['seed']==s.s and a['i']==s.meta['i']
            and a['referenceKm']==u['referenceKm']==np.pi*R/1000 and a['reach']==u['reach']==row['reach'],
            'unbound route surface')
    endpoints=t.address([v['token'] for v in a['ends']])
    for k,v in zip(endpoints,a['ends'],strict=True):
        assert t.parent[k]==v['cell'] and t.access[v['cell']]==v['access'] and t.body[v['cell']]==v['body']
    expected=np.where(t.liquid,(~t.liquid[p.neighbors]).mean(1),0.)
    assert np.array_equal(expected,a['choke'])
    crossing=(t.z[t.i]>0)!=(t.z[t.j]>0)
    assert np.array_equal(np.minimum(t.bank,t.water),t.i[crossing])
    assert np.array_equal(np.maximum(t.bank,t.water),t.j[crossing])
    transfer=np.array(a['transfer'],float)
    open_=(s.coast['signals']&1).any(1)
    assert np.array_equal(open_,np.isfinite(transfer))
    # A transfer that is never open must not be a possible edge of any relaxed graph.
    allow=np.ones(len(t.i),bool)
    allow[crossing]=open_[s.coast['link']]
    extra=np.zeros(len(t.i))
    extra[crossing]=transfer[s.coast['link']]
    density=np.asarray(a['movement'])
    g=cost_graph(t.parent,t.i[allow],t.j[allow],t.km[allow],density,extra[allow],a['referenceKm'])
    state=reach(s)
    search=CalendarSearch(g,t.parent,s.calendar[state['maximal']])
    return a,endpoints,search,row,extra
