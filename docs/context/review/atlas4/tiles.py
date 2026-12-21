"""Common land/water graph on the two equal-area charts. No consumer decisions."""
from dataclasses import dataclass
import numpy as np
from scipy.sparse import csr_matrix
from scipy.sparse.csgraph import connected_components, dijkstra
from settings import VERSION
from pin import KM, SHAPE, digest
from sphere import xyz, arc, N
from geography import labels, LIMIT
from region import refine


def components(mask,i,j):
    """Stable anchor for each component. Invalid cells never get a usable ID."""
    groups=labels(mask,i,j)
    anchor=np.full(len(mask),len(mask))
    cells=np.flatnonzero(mask)
    np.minimum.at(anchor,groups[cells],cells)
    return np.where(mask,anchor[groups],-1)


def symmetric(size,a,b,cost):
    if (len(a)!=len(b) or len(b)!=len(cost) or np.any(a==b) or
            not np.isfinite(cost).all() or np.any(cost<=0)):
        raise ValueError('invalid edge')
    x=csr_matrix((cost,(a,b)),shape=(size,size))
    g=x+x.T
    if g.nnz!=2*len(a):
        raise ValueError('duplicate cost')
    return g


def assemble(p,x):
    reg=refine(p,x)
    ids=reg['ids']
    if not np.array_equal(reg['z'],x['fineZ']) or not np.array_equal(ids,x['fineIds']):
        raise ValueError('missing or altered refinement')
    rank=np.full(N,-1,dtype=np.int32)
    rank[ids]=np.arange(len(ids))
    coarse=np.flatnonzero(rank<0)
    keys=(ids[:,None]*64+np.arange(64)).ravel()
    tokens=np.r_[-1-coarse,keys].astype(np.int32)
    parent=np.r_[coarse,keys//64].astype(np.int32)
    n=len(tokens)
    start=np.empty(N,np.int32)
    start[coarse]=np.arange(len(coarse))
    start[ids]=len(coarse)+64*np.arange(len(ids))
    points=np.vstack([p.xyz[coarse],xyz(keys//64%256+(keys%8-3.5)/8,
                                        keys//64//256+(keys%64//8-3.5)/8)]) if keys.size else p.xyz.copy()
    # Coarse/coarse once. For mixed edges only the fine side enumerates all faces.
    macro=(rank[p.i]<0)&(rank[p.j]<0)
    neighbor=reg['neighbors'].ravel()
    source=np.repeat(np.arange(len(coarse),n,dtype=np.int32),4)
    dest=start[neighbor//64]+np.where(rank[neighbor//64]<0,0,neighbor%64)
    keep=(source<dest)|(dest<len(coarse))
    i=np.r_[source[keep],start[p.i[macro]]]
    j=np.r_[dest[keep],start[p.j[macro]]]
    code=np.minimum(i,j).astype(np.int64)*n+np.maximum(i,j)
    edges=np.unique(code)
    i,j=(v.astype(np.int32) for v in np.divmod(edges,n))
    km=arc(points[i],points[j])/1000
    z=np.r_[x['z'][coarse],reg['z'].ravel()]
    if not np.isfinite(z).all() or not np.array_equal(z>0,x['z'][parent]>0):
        raise ValueError('parent sign')
    assert np.allclose(np.bincount(parent,weights=np.where(tokens>=0,1/64,1)),1.,atol=0,rtol=0)
    cross=parent[i]!=parent[j]
    keys=np.unique(np.minimum(parent[i[cross]],parent[j[cross]])*N+
                   np.maximum(parent[i[cross]],parent[j[cross]]))
    assert np.array_equal(keys,np.unique(p.i*N+p.j))
    assert np.all(km>0) and np.isfinite(km).all()
    return tokens,parent,start,points,z,i,j,km


def attest(p,s,water,land,wet):
    # The edge must have both fine addresses in the reciprocal adjacency table.
    if (len(water)!=len(land) or np.any(water<0) or np.any(water>=len(s.parent)) or
            np.any(land<0) or np.any(land>=len(s.parent))):
        raise ValueError('landing index')
    a,b=s.parent[water],s.parent[land]
    if not np.all((s.z[water]<=0)&(s.z[land]>0)&(wet[b]==0)&(s.tokens[water]>=0)&
                  (s.tokens[land]>=0)&(p.neighbors[a]==b[:,None]).any(1)):
        raise ValueError('wet or invalid landfall')
    code=np.minimum(water,land).astype(np.int64)*len(s.tokens)+np.maximum(water,land)
    if (len(np.unique(code))!=len(code) or
            not np.isin(code,s.i.astype(np.int64)*len(s.tokens)+s.j).all()):
        raise ValueError('unmeasured or duplicate shore contact')


@dataclass
class Tiles:
    tokens:np.ndarray
    parent:np.ndarray
    start:np.ndarray
    xyz:np.ndarray
    z:np.ndarray
    i:np.ndarray
    j:np.ndarray
    km:np.ndarray

    def address(self,tokens):
        t=np.asarray(tokens,dtype=np.int64)
        cells=np.where(t<0,-1-t,t//64)
        if np.any((cells<0)|(cells>=N)):
            raise ValueError('unknown parent')
        idx=self.start[cells]+np.where(t<0,0,t%64)
        if np.any(idx>=len(self.parent)) or not np.array_equal(self.tokens[idx],t):
            raise ValueError('wrong resolution')
        return idx

    def graph(self,parents):
        active=parents[self.parent]
        mask=active[self.i]&active[self.j]
        return symmetric(len(self.parent),self.i[mask],self.j[mask],self.km[mask])

    def lands(self,p,wet):
        if wet.shape!=(N,) or not np.isin(wet,[0.,1.]).all():
            raise ValueError('lake mask')
        depth=self.z[self.start]
        if np.any((depth<=0)&(wet!=1)):
            raise ValueError('missing structural water')
        self.wet=wet
        self.liquid=depth<=0
        self.clear=(depth>0)&(wet==0)
        self.body=components(~self.liquid,p.i,p.j)
        self.sea=components(self.liquid,p.i,p.j)
        self.access=components(self.clear,p.i,p.j)
        self.sizes=np.bincount(self.body[self.body>=0],minlength=N)
        self.seas=np.bincount(self.sea[self.sea>=0],minlength=N)
        self.ocean=int(self.seas.argmax())
        self.marine=self.sea==self.ocean
        self.seaNet=self.graph(self.liquid)
        self.landNet=self.graph(self.clear)
        valid=(self.z[self.i]>0)!=(self.z[self.j]>0)
        a,b=self.i[valid],self.j[valid]
        shore=np.where(self.z[a]>0,a,b)
        water=np.where(self.z[a]>0,b,a)
        dry=self.clear[self.parent[shore]]
        self.flooded=int((~dry).sum())
        a,b=shore[dry],water[dry]
        attest(p,self,b,a,wet)
        self.coastDistance=self.km[valid][dry]
        self.bank,self.water=a,b
        self.shoreSlope=(self.z[a]-self.z[b])*KM/self.coastDistance
        # A port is a physical contact, never a body ID or a hub across unconnected seas.
        self.portToken=np.column_stack([self.tokens[a],self.tokens[b]])
        self.hinterland=self.access[self.parent[a]]
        self.area=self.body[self.parent[a]]
        self.oceanId=self.sea[self.parent[b]]
        assert np.all(self.seaNet.indptr[b+1]>self.seaNet.indptr[b])
        assert np.all(self.landNet.indptr[a+1]>self.landNet.indptr[a])
        return self

    def cover(self,g,groups,ports):
        count,actual=connected_components(g,directed=False)
        valid=groups[self.parent]>=0
        relation=np.unique(groups[self.parent[valid]].astype(np.int64)*len(self.parent)+actual[valid])
        # Every parent belongs to exactly one mixed component and conversely.
        assert len(relation)==len(np.unique(groups[groups>=0]))==len(np.unique(actual[valid]))
        assert count==len(relation)+int((~valid).sum())
        if not len(ports):
            return dict(components=len(relation),terminals=0,reachable=0)
        unique=np.unique(ports)
        dist,pred,source=dijkstra(g,indices=unique,return_predecessors=True,min_only=True)
        reached=np.isfinite(dist)
        assert np.array_equal(reached,np.isin(actual,actual[unique]))
        assert np.all(dist[unique]==0) and np.all(source[unique]==unique)
        ids=np.flatnonzero(reached&(dist>0))
        v=pred[ids]
        edge=g[ids,v].A1
        assert np.all(v>=0) and np.all(edge>0) and np.allclose(dist[v]+edge,dist[ids])
        assert np.array_equal(source[v],source[ids])
        # Voronoi frontiers join actual predecessor paths on both sides.
        a,b=g.nonzero()
        use=(a<b)&reached[a]&(source[a]!=source[b])
        fronts=np.unique(np.minimum(source[a[use]],source[b[use]]).astype(np.int64)*len(dist)+
                         np.maximum(source[a[use]],source[b[use]]))
        left,right=np.divmod(fronts,len(dist))
        connected=labels(np.isin(np.arange(len(dist)),unique),left,right)
        assert len(np.unique(connected[unique]))==len(np.unique(actual[unique]))
        assert np.all(actual[left]==actual[right])
        return dict(components=len(relation),servedComponents=len(np.unique(actual[unique])),
                    terminals=len(unique),reachable=int(reached.sum()),edges=g.nnz//2,
                    directFrontiers=len(fronts),frontierHash=digest(left,right),forest=digest(pred,source),
                    maxAccessKm=float(dist[ids].max()) if len(ids) else 0.)

    def coverage(self,p,o):
        water=self.cover(self.seaNet,self.sea,self.water)
        dry=self.cover(self.landNet,self.access,self.bank)
        seasons=(o['open'][8:,self.parent[self.water]]>0)&(o['lake'][8:,self.parent[self.bank]]==0)
        for k in range(4):
            assert not np.any(seasons[k]&(o['temperature'][8+k,self.parent[self.water]]<273.15))
        self.operable=seasons
        openPorts=self.oceanId==self.ocean
        return dict(totalNodes=len(self.parent),land=dry,water=water,tokenHash=digest(self.tokens),
            physical=p.hash,landfalls=len(self.water),blockedByLake=self.flooded,
            shoreHash=digest(self.portToken),ocean=self.ocean,openCoast=int(np.sum(openPorts)),
            external=int(np.sum(~openPorts)),maritimeAccessBySeason=seasons.sum(axis=1).tolist(),
            perennialEndpoints=int(seasons.all(0).sum()),closedAllYear=int((~seasons.any(0)).sum()),
            lowSupports=int(np.sum(self.sizes[self.area]<7)),
            lowIslands=len(np.unique(self.area[self.sizes[self.area]<7])),
            islandBodies=len(np.unique(self.area[self.sizes[self.area]<LIMIT])))


def surface(p,x,o):
    return Tiles(*assemble(p,x)).lands(p,o['wetFraction'][-1])
