"""Finite equal-area depression hierarchy. Height in V and stocks in kg/m²."""
import ctypes
from functools import lru_cache
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
import numpy as np
from pin import KM

RHO=1020.
KGM=KM*1000*RHO
NODE=np.dtype([(k,'i4') for k in 'a b entry terminal lo hi start end outlet'.split()]+
              [(k,'f8') for k in ('cap','mass','passed')],align=True)
COLUMN=np.dtype([('cell','i4'),('leaf','i4'),('dz','f8'),('frac','f8')],align=True)


@lru_cache(None)
def kernel():
    with TemporaryDirectory() as d:
        path=Path(d)/'lake.so'
        subprocess.run(['cc','-std=c99','-O3','-shared','-fPIC',str(Path(__file__).with_suffix('.c')),
                        '-lm','-o',str(path)],check=True)
        op=ctypes.CDLL(str(path)).route
    ptr=np.ctypeslib.ndpointer
    state=ptr(np.float64,flags=('C_CONTIGUOUS','ALIGNED','WRITEABLE'))
    op.argtypes=[ptr(NODE),ctypes.c_int,ctypes.c_int,ptr(COLUMN),ptr(np.int32),ctypes.c_int]+[state]*4
    op.restype=None
    return op


class Basins:
    def __init__(self,p,z,down,wet=None):
        self.area=float(p.area)
        self.shape=z.shape
        if (down.shape!=z.shape or (wet is not None and wet.shape!=z.shape)
                or not np.issubdtype(down.dtype,np.integer) or not 0<self.area<np.inf
                or np.any((down < -1)|(down>=z.size))):
            raise ValueError('Grid, area or address mismatch')
        z=self.z=z.ravel()
        down=self.down=down.ravel()
        frac=self.frac=1.-(wet.ravel() if wet is not None else (z<=0))
        if not (np.isfinite(z).all() and np.all((frac>=0)&(frac<=1)) and (z<=0).any()):
            raise ValueError('Need finite heights, valid area and an ocean')
        ids=np.arange(len(z))
        term=np.where(down<0,ids,down)
        if hasattr(p,'neighbors'):
            local=(p.neighbors==down[:,None]).any(axis=1)
            if np.any((down>=0)&~local):
                raise ValueError('Nonlocal drainage')
        if np.any((down>=0)&((z[term]>=z)|(z<=0))):
            raise ValueError('Receiver must be lower')
        while not np.array_equal(term,term[term]):
            term=term[term]
        self.labels=np.where(z>0,term,-1).reshape(self.shape)
        sinks=np.flatnonzero((z>0)&(down<0))
        self.leaves=m=len(sinks)
        leaf=np.zeros(len(z),np.int32)
        leaf[sinks]=np.arange(1,m+1)
        leaf=self.leaf=leaf[term]
        tree=np.zeros(2*m+1,NODE)
        tree['terminal'][1:m+1]=sinks
        edges=self.edges={}
        parent=np.arange(len(tree))
        def find(a):
            while parent[a]!=a:
                parent[a]=parent[parent[a]]
                a=parent[a]
            return a
        def saddle(a,i,j,h):
            edges[a]=(int(i),int(j),float(h))
            tree[a]['entry']=leaf[j]
            tree[a]['outlet']=term[j]
        # Kruskal on the quotient graph of steepest-descent catchments.
        # Ties use the original face order; reverse links never create cycles.
        i,j=p.i,p.j
        cross=leaf[i]!=leaf[j]
        i,j=i[cross],j[cross]
        height=np.maximum(z[i],z[j])
        roots=[]
        size=m+1
        for k in np.argsort(height,kind='stable'):
            u,v=i[k],j[k]
            a,b=find(leaf[u]),find(leaf[v])
            if a==b:
                continue
            if not a:
                a,b,u,v=b,a,v,u
            saddle(a,u,v,height[k])
            if b:
                saddle(b,v,u,height[k])
                tree[size]['a'],tree[size]['b']=a,b
                parent[a]=parent[b]=size
                size+=1
            else:
                roots.append(a)
                parent[a]=0
        if len(edges)!=size-1:
            raise ValueError('Disconnected drainage')
        self.tree=tree=tree[:size]
        self.roots=np.array(roots[::-1],np.int32)
        byleaf=np.argsort(leaf,kind='stable')
        offsets=np.r_[0,np.bincount(leaf,minlength=m+1).cumsum()]
        columns=[]
        counter=0
        cursor=0
        def build(index):
            nonlocal counter,cursor
            n=tree[index]
            a,b=n['a'],n['b']
            n['lo']=counter
            if a:
                cells=np.concatenate((build(a),build(b)))
            else:
                cells=byleaf[offsets[index]:offsets[index+1]]
                counter+=1
            n['hi']=counter-1
            h=edges[index][2]
            wetcells=cells[(z[cells]<h)&(frac[cells]>0)]
            ordered=wetcells[np.argsort(z[wetcells],kind='stable')]
            block=np.zeros(len(ordered),COLUMN)
            if len(block):
                block['cell'],block['leaf']=ordered,leaf[ordered]
                block['dz']=(z[ordered]-z[ordered[0]])*KGM
                block['frac']=frac[ordered]
            columns.append(block)
            n['start'],n['end']=cursor,cursor+len(block)
            cursor+=len(block)
            n['cap']=max(((h-z[ordered])*frac[ordered]).sum()*KGM,
                         tree[a]['cap']+tree[b]['cap'])
            return cells
        for r in self.roots:
            build(r)
        self.columns=np.concatenate(columns) if columns else np.zeros(0,COLUMN)
        self.op=kernel()

    def route(self,lake,land,liquid):
        if any(s.shape!=self.shape for s in (lake,land,liquid)):
            raise ValueError('Reservoir shape')
        returned=np.zeros_like(lake)
        self.op(self.tree,len(self.tree),self.leaves,self.columns,self.roots,len(self.roots),
                lake,land,liquid,returned)
        return returned

    def report(self,lake):
        tree=self.tree
        ocean=self.roots[tree['entry'][self.roots]==0]
        passed=tree['passed']*self.area
        water=lake.ravel()
        return dict(leaves=self.leaves,merges=len(tree)-1-self.leaves,roots=len(self.roots),
                    capacityM3=float(tree['cap'][self.roots].sum()*self.area/RHO),
                    oceanReturnKg=float(passed[ocean].sum()),
                    internalTransfersKg=float(passed.sum()-passed[ocean].sum()),
                    lakeKg=float(water.sum()*self.area),lakeM3=float(water.sum()*self.area/RHO),
                    wetM2=float(self.frac[water>0].sum()*self.area),
                    peakCell=int(water.argmax()) if water.any() else None,
                    maxKgM2=float(water.max()))

    def trace(self,index):
        """One crossing, from flooded-side terminal via saddle to real inlet."""
        i,j,h=self.edges[index]
        def descend(k):
            path=[int(k)]
            while self.down[k]>=0:
                k=self.down[k]
                path.append(int(k))
            return path
        path=descend(i)[::-1]+descend(j)
        n=self.tree[index]
        assert path[-1]==n['outlet'] and h==max(self.z[path])
        return dict(node=int(index),edge=[i,j],path=path,saddleV=h,
                    receiver=path[-1],directOcean=not bool(n['entry']),
                    capacityM3=float(n['cap']*self.area/RHO),
                    passedKg=float(n['passed']*self.area))

    def curve(self,index):
        """Exact breakpoints, right-hand area at each bed, left-hand at spill."""
        n=self.tree[index]
        c=self.columns[n['start']:n['end']]
        h=self.edges[index][2]
        heights,start=np.unique(self.z[c['cell']],return_index=True)
        area=np.add.reduceat(c['frac'],start).cumsum()*self.area
        levels=np.r_[heights,h]
        volume=np.r_[0.,(np.diff(levels)*area*KGM/RHO).cumsum()]
        return dict(levelV=levels.tolist(),areaM2=np.r_[area,area[-1] if area.size else 0.].tolist(),
                    volumeM3=volume.tolist())
