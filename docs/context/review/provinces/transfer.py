"""Reallocate complete profiles on intact parcels before G projection."""
import sys,json,hashlib
from pathlib import Path
from collections import defaultdict
import shapely as sh
import numpy as np
here=Path(__file__).resolve().parent
sys.path.insert(0,str(here.parent/'bounded'))
from native import generate
from source import b,S,catalog,project

def read(f):return json.loads(Path(f).read_bytes())
def sha(data):return hashlib.sha256(data).hexdigest()
def write(f,obj):
    f.write_text(json.dumps(obj,allow_nan=False,separators=(',',':'),default=lambda x:x.tolist())+'\n')

def transfer(parts,recs,meta,p,key):
    fixed={(k.rsplit('/',1)[0],idx[0]) for k,idx in meta['paths']}
    size={o['key']:o['area']/o['cells'] for o in meta['origins']}
    hosts=defaultdict(dict)
    for k,(g,(v,role,_)) in enumerate(zip(parts,recs,strict=True)):
        if role=='core' and (g.source,v) not in fixed and abs(g.polygon.area-size[g.source])<1e-10:
            assert v not in hosts[g.source]
            hosts[g.source][v]=k
    indices=sorted(k for h in hosts.values() for k in h.values())
    poly=np.array([parts[k].polygon for k in indices])
    a,c=sh.STRtree(poly).query(poly,predicate='intersects')
    a,c=a[a<c],c[a<c]
    common=sh.intersection(poly[a],poly[c])
    keep=(sh.get_dimensions(common)==1)&(sh.length(common)>1e-9)
    adjacent=sorted((indices[u],indices[v]) for u,v in zip(a[keep],c[keep]))
    def owner(k):return parts[k].source
    def outside(e):return owner(e[0])!=owner(e[1])
    def matched(x,y):
        return p[x]>=0 and p[x]==p[y] and (abs(x-y)==360 or
            (x//360==y//360 and (x-y)%360 in (1,359)))
    def options(left,right):
        for x in hosts[left]:
            if p[x]<0:continue
            for y in (x-360,x+360,360*(x//360)+(x+1)%360,360*(x//360)+(x-1)%360):
                if y in hosts[right] and matched(x,y):yield x,y
    todo={}
    occupied=set()
    taken=defaultdict(set)
    out={}
    pairs=[]
    for a,c in sorted(adjacent,key=lambda e:not outside(e)):
        if a in occupied or c in occupied:continue
        L,R=owner(a),owner(c)
        if (L,R) not in todo:todo[L,R]=list(options(L,R))
        candidates=todo[L,R]
        while candidates:
            x,y=candidates.pop()
            if x in taken[L] or y in taken[R]:continue
            out[a]=x
            out[c]=y
            taken[L].add(x)
            taken[R].add(y)
            occupied.update((a,c))
            pairs.append([a,c,x,y,int(p[x]),L!=R])
            break
    null=out.copy()
    for name,pool in hosts.items():
        seats=[k for k in pool.values() if k not in occupied]
        rest=[v for v in pool if v not in taken[name]]
        chosen=[k for k in pool.values() if k in occupied]
        for k in seats:
            v=recs[k][0]
            if v not in taken[name]:out[k]=null[k]=v
        spare=[v for v in rest if pool[v] in occupied]
        for k,v in zip([k for k in seats if k not in out],spare,strict=True):out[k]=null[k]=v
        rng=b.random_stream(key,['06a2k-pair-null-v1',int(name.split('/')[-1])])
        for k,v in zip(chosen,rng.permutation([out[k] for k in chosen]),strict=True):null[k]=int(v)
        for mapping in (out,null):
            assert sorted(mapping[k] for k in pool.values())==sorted(pool)
    maps={'J':{k:recs[k][0] for k in indices},'pairs':out,'null':null}
    metric={k:sum(matched(m[a],m[c]) for a,c in adjacent) for k,m in maps.items()}
    return maps,dict(pairs=len(pairs),cross=sum(x[-1] for x in pairs),eligible=len(indices),
        edges=len(adjacent),externalEdges=sum(map(outside,adjacent)),realized=metric,
        links=sha(json.dumps(pairs).encode())),pairs

def build(D,i,stream='historical'):
    keys=read(here/'keys.json')[i]
    seed=str(keys['seed'])
    conf=keys[stream]
    key=conf['key']
    db=catalog(D)
    parts,recs,meta=generate(key,db)
    p=np.load(D/'observed.npz')['p']
    maps,metric,pairs=transfer(parts,recs,meta,p,key)
    assert transfer(parts,recs,meta,np.where(p>=0,10000-p,-1),key)[0]==maps
    assert transfer(parts,recs,meta,np.full_like(p,-1),key)[1]['pairs']==0
    write(D/(stream+seed+'-pairs.json'),pairs)
    results={}
    areas=sh.area([g.polygon for g in parts])/S**2
    for name,order in maps.items():
        dest=D/(stream+'-'+name)
        for directory in [dest/'j',dest/'i']:directory.mkdir(exist_ok=True,parents=True)
        records=[(order.get(k,v),role,path) for k,(v,role,path) in enumerate(recs)]
        mapped,layers,x,f,err=project(parts,records,db,(256,128,S))
        stock=areas@db['pair'][[v for v,_,_ in records]].reshape(len(parts),12)
        if name=='J':
            init=stock
            original=f
            assert records==recs
        assert np.array_equal(f,original)
        relative=np.max(abs(stock-init)/np.maximum(init,1))
        assert relative<1e-10
        profiles={v:[str(db['typ'][v]),db['pair'][v].reshape(12).tolist()] for v in sorted(set(r[0] for r in recs))}
        pieces=[[part.source,*rec,sha(part.polygon.wkb)] for part,rec in zip(parts,records,strict=True)]
        cells=[[] for _ in x]
        for c,h,a in mapped['witnesses']:cells[c].append([h,a])
        src=dict(version='local-registry-lab-v1',seed=int(seed),source=meta['hash'] if name=='J' else
                 b.digest(['06a2k-links-v1',meta['hash'],records]),owners=[o['key'] for o in meta['origins']],
                 pieces=pieces,profiles=profiles,cells=cells)
        raw=json.dumps(src,separators=(',',':'),allow_nan=False).encode()
        root=dict(seed=int(seed),source=src['source'],registry=sha(raw),owners=len(src['owners']),pieces=len(parts),
            witnesses=len(mapped['witnesses']),profiles=len(profiles),zeroSediment=int((layers[:,1:6:2].sum(1)==0).sum()))
        if name=='J' and stream=='historical':
            assert root==read(here.parent/'local-material/registry.json')[i]
        (dest/(seed+'-registry.json')).write_bytes(raw)
        write(dest/(seed+'-root.json'),root)
        write(dest/(seed+'-input.json'),dict(seed=int(seed),macroSeed=conf['macroSeed'],inventory=conf['inventory'],
                   columns=np.c_[x[:,0],x[:,1]/x[:,0]],fractions=f,width=256,height=128))
        results[name]=dict(root=root,stock=stock,relative=relative,projection=err,
            moved=sum(v!=recs[h][0] for h,v in order.items()))
    write(D/(stream+seed+'-stocks.json'),dict(seed=seed,stream=stream,organization=metric,results=results))
    print(seed,metric,flush=True)
if __name__=='__main__':build(Path(sys.argv[1]),int(sys.argv[2]),*sys.argv[3:])
