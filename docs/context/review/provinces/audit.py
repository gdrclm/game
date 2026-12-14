"""K2–K4. Only Earth inputs. No world, plate, eligibility or modern shoreline."""
import sys, json, hashlib, collections
from pathlib import Path
import numpy as np
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components
from scipy import ndimage as nd
import shapefile
import shapely as sh
from shapely.geometry import shape
here=Path(__file__).resolve().parent
sys.path.insert(0,str(here.parent/'composite'))
from survey import load,s,b,S,CELL,MARGINS
D=Path(sys.argv[1])
def digest(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()
def save(name,data):
    (D/name).write_text(json.dumps(data,ensure_ascii=False,allow_nan=False,indent=1,
        default=lambda x:x.tolist())+'\n')
files=sorted(p for p in D.iterdir() if p.suffix in ('.dbf','.prj','.shp','.shx') or p.name.endswith('.tar.gz'))
hashes={p.name:digest(p) for p in files}
assert len(hashes)==14
if (here/'hashes.json').exists():
    assert hashes==json.loads((here/'hashes.json').read_text())
save('hashes.json',hashes)
t,data,ids,lat,_,_=load(D)
core=np.isin(t,s.QUIET[1:])
margin=np.isin(t,MARGINS)
grid=np.arange(64800).reshape(180,360)
y,x=np.divmod(grid.ravel(),360)
area=(np.sin(np.radians(90-y))-np.sin(np.radians(89-y)))*np.pi/180*s.R**2/CELL
assert abs(area.sum()-32768)<1e-8
i=np.r_[grid[:-1].ravel(),grid.ravel()]
j=np.r_[grid[1:].ravel(),np.roll(grid,-1,1).ravel()]
def labels(u,v,good,n):
    graph=coo_matrix((np.ones(int(good.sum())),(u[good],v[good])),shape=(n,n))
    return connected_components(graph,directed=False)[1]
def components(mask,field=None,wrap=True,corner=False):
    a,c=i,j
    if corner:
        a=np.r_[a,grid[:-1].ravel(),grid[:-1].ravel()]
        c=np.r_[c,np.roll(grid[1:],1,1).ravel(),np.roll(grid[1:],-1,1).ravel()]
    good=mask[a]&mask[c]
    if field is not None: good &= field[a]==field[c]
    if not wrap:good &= abs(x[a]-x[c])<2
    z=labels(a,c,good,len(mask))
    w=np.bincount(z[mask],area[mask])
    top=z==w.argmax()
    return dict(count=np.count_nonzero(w),max=w.max(),total=w.sum(),
                maxDonors=len(set(ids[top&core])),singletons=(np.bincount(z[mask])==1).sum())
tests=dict(same=components(core,t),corner=components(core,t,corner=True),
           cut=components(core,t,False),ignoreType=components(core),inclMargins=components(core|margin))
assert tests['same']['count']==len(b.OBS['donors'])==146
donors=[]
for d in b.OBS['donors']:
    a=ids==d['id']
    assert abs(d['area']/S**2-area[a].sum())<1e-8
    # Roll away the longitude seam before inspecting holes and articulation pixels.
    cut=np.flatnonzero(~a.reshape(180,360).any(axis=0))[0]
    m=np.roll(a.reshape(180,360),-cut,axis=1)
    g=np.roll(area.reshape(180,360),-cut,axis=1)
    u,v=np.where(m)
    box=np.s_[u.min():u.max()+1,v.min():v.max()+1]
    m=m[box].copy()
    holes=nd.binary_fill_holes(m,structure=np.ones((3,3)))&~m
    splits=branches=0
    for r,c in zip(*np.where(m)):
        m[r,c]=False
        n=nd.label(m)[1]
        m[r,c]=True
        splits+=n>1
        branches+=n>=3
    donors.append([d['id'],d['code'],area[a].sum(),nd.label(holes,np.ones((3,3)))[1],
        g[box][holes].sum(),splits,branches])
assert abs(max(z[2] for z in donors)-tests['same']['max'])<1e-8
# Conservative projection onto a whole-sphere equal-area diagnostic grid, no transfer of the outline.
def rebin(n,m):
    def overlap(a,c):
        return np.maximum(0,np.minimum(a[1:,None],c[None,1:])-np.maximum(a[:-1,None],c[None,:-1]))
    a=overlap(np.linspace(-1,1,n+1),-np.cos(np.linspace(0,np.pi,181)))
    c=overlap(np.linspace(0,1,m+1),np.linspace(0,1,361))
    w=a@core.reshape(180,360)@c.T*n*m/2
    assert abs(w.sum()*32768/n/m-area[core].sum())<1e-8
    ix=np.arange(n*m).reshape(n,m)
    u=np.r_[ix[:-1].ravel(),ix.ravel()]
    v=np.r_[ix[1:].ravel(),np.roll(ix,1,1).ravel()]
    mask=w.ravel()>.5
    k=labels(u,v,mask[u]&mask[v],n*m)
    z=np.bincount(k[mask])*32768/n/m
    return dict(resolution=[m,n],mixed=((w>1e-10)&(w<1-1e-10)).sum(),total=z.sum(),max=z.max(),n=np.count_nonzero(z))
resolution=[rebin(n,2*n) for n in (64,128,256)]
info={}
boxes=sh.box(x-180,89-y,x-179,90-y)
centers=sh.points(x-179.5,89.5-y)
def overlay(name):
    db=shapefile.Reader(str(D/name),encoding='latin1' if name=='cratons' else 'utf8')
    assert 'WGS_1984' in (D/(name+'.prj')).read_text()
    geo=np.array([shape(a.__geo_interface__) for a in db.shapes()])
    assert sh.is_valid(geo).all()
    meta=db.records()
    # Row ordinal is local to the pinned file. DBF id is not unique.
    tree=sh.STRtree(geo)
    def lookup(objects,predicate):
        a,c=tree.query(objects,predicate=predicate)
        z=np.full(len(x),-1)
        n=np.bincount(a,minlength=len(x))
        z[a]=c
        z[n>1]=-2
        return z,n
    edges,n=lookup(boxes,'intersects')
    info[name]=dict(rows=len(meta),ids=len(set(r.id for r in meta)),boxes=(n>0).sum(),coreBoxes=(core&(n>0)).sum())
    if name=='oc_boundaries':return
    mid,hits=lookup(centers,'within')
    full,h=lookup(boxes,'covered_by')
    # No crossing or ambiguity even if another polygon merely touches a corner.
    full[n!=1]=-1
    assert np.all(mid[full>=0]==full[full>=0])
    info[name].update(centerMissing=(hits==0).sum(),centerOverlap=(hits>1).sum(),
       centerCore=(core&(mid>=0)).sum(),wholeCore=(core&(full>=0)).sum(),
       wholeCoreArea=area[core&(full>=0)].sum())
    return meta,mid,full
records,mid,whole=overlay('global_gprv')
cratons,_,crat=overlay('cratons')
overlay('oc_boundaries')
con=np.array([r.crust_type=='continental' for r in records])
def eligible(k):return (k>=0)&con[k]
p=np.where(eligible(whole),whole,-1)
def cross(k):
    mask=core&eligible(k)
    a=collections.defaultdict(set)
    d=collections.defaultdict(set)
    for u,v in zip(ids[mask],k[mask]):
        a[int(u)].add(int(v)); d[int(v)].add(int(u))
    touched=core[i]&core[j]&(ids[i]!=ids[j])&mask[i]&mask[j]
    same=touched&(k[i]==k[j])
    return dict(cells=mask.sum(),area=area[mask].sum(),donors=len(a),multiDonors=sum(len(v)>1 for v in a.values()),
        provinces=len(d),multiProvinces=sum(len(v)>1 for v in d.values()),edges=touched.sum(),shared=same.sum(),
        distinctPairs=len(set(zip(np.minimum(ids[i[same]],ids[j[same]]),np.maximum(ids[i[same]],ids[j[same]])))),
        inside=components(mask,k))
def controls(v):
    # Shuffle within donor, preserving class, number of labels and the exact missing-data pattern.
    def score(w):
        subset=core[i]&core[j]&(ids[i]!=ids[j])&(w[i]>=0)&(w[j]>=0)
        return [subset.sum(),(subset&(w[i]==w[j])).sum()]
    rng=np.random.default_rng(0x6A2)
    pieces=[np.flatnonzero((ids==o)&(v>=0)) for o in np.unique(ids[core])]
    samples=[]
    for _ in range(199):
        z=v.copy()
        for u in pieces:z[u]=rng.permutation(v[u])
        samples.append(score(z))
    roll=[score(np.roll(v.reshape(180,360),r,1).ravel()) for r in range(1,360)]
    def describe(q):
        a,b=np.array(q).T
        return np.percentile(np.array([a,b,b/a]).T,[0,50,100],axis=0)
    return dict(observed=score(v),permuted=describe(samples),rolled=describe(roll))
# No inferred transitive joins. Require exact unambiguous reciprocal attribution.
index=collections.defaultdict(list)
for h,r in enumerate(records):index[r.prov_name].append(h)
edges=set()
for h,r in enumerate(records):
    for name in (r.conjugate1,r.conjugate2):
        if name and len(index[name])==1 and h!=index[name][0]:edges.add((h,index[name][0]))
reciprocal=sorted((u,v) for u,v in edges if u<v and (v,u) in edges)
def link(u,v):
    return [records[u].prov_name,records[v].prov_name,*[area[(p==h)&core].sum() for h in (u,v)]]
links=[link(*pair) for pair in reciprocal]
# Test spatial transfer of present profiles at fixed type. No fitted decay constant.
def gradient(lag):
    u=grid[:180-lag].ravel(); v=grid[lag:].ravel()
    ok=core[u]&(ids[u]==ids[v])&(p[u]>=0)&(p[v]>=0)
    out=[]
    for q in (ok&(p[u]==p[v]),ok&(p[u]!=p[v])):
        out.append([q.sum(),np.mean(abs(data[u[q],0]-data[v[q],0])) if q.any() else None])
    return [lag,*out]
save('audit.json',dict(cellKm2=CELL,stepKm=CELL**.5,stepDegrees=S,coreCells=core.sum(),segmentation=tests,
    resolution=resolution,overlays=info,center=cross(mid),whole=cross(whole),
    cratonOverlap=(core&(crat>=0)&(p>=0)).sum(),coreTransitions=(core[i]&margin[j]|margin[i]&core[j]).sum(),
    typeEdges=(core[i]&core[j]&(ids[i]!=ids[j])).sum(),wholeNull=controls(p),
    centerNull=controls(np.where(eligible(mid),mid,-1)),directed=len(edges),reciprocal=links,
    gradient=[gradient(r) for r in (1,2,4,8,16)],
    donorColumns=['component','class','area','holes','holeArea','cutVertices','threeWayCuts'],donors=donors))
np.savez(D/'observed.npz',p=p,ids=ids,core=core,t=t,T=data[:,0],area=area)
