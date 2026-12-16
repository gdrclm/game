"""Measure physical outcomes only after the experiment. Fine incidence follows J diagnose.py."""
import json,gzip,sys,itertools
from collections import defaultdict,Counter
from pathlib import Path
import numpy as np
from scipy import ndimage as nd,sparse
from scipy.spatial import cKDTree
root=Path(__file__).resolve().parent
sys.path.insert(0,str(root.parent/'mainland'))
from forms import describe as morphology
D=Path(sys.argv[1])
def read(p):return json.loads(Path(p).read_bytes())
def macro(x):return np.array(x).reshape(128,256)
def encode(x):return x.tolist()
def summary(x):return np.percentile(x,[0,25,50,75,100]) if len(x) else []
def group(x):
    labels,n=nd.label(x)
    return labels,np.bincount(labels.ravel(),minlength=n+1)[1:]
def patch(x):return group(x)[1].max(initial=0)
def overlap(x,y):
    i,a=group(x)
    j,b=group(y)
    edges=Counter(zip(i[x&y],j[x&y]))
    ix,iy=(Counter(k[d] for k in edges) for d in [0,1])
    return dict(lost=(x&~y).sum(),new=(y&~x).sum(),iou=(x&y).sum()/max(1,(x|y).sum()),
        split=sum(v>1 for v in ix.values()),merge=sum(v>1 for v in iy.values()),gone=len(a)-len(ix),born=len(b)-len(iy))
def describe(mask):
    l,area=group(mask)
    edge=np.unique(np.r_[l[0],l[-1],l[:,0],l[:,-1]])
    inner=area[~np.isin(np.arange(1,len(area)+1),edge)]
    return dict(total=mask.sum(),n=len(area),max=area.max(initial=0),innerMax=inner.max(initial=0),inside=len(inner))

def regional(folder,seed,c,m,e,reg,fields):
    def pref(path,suffix):return folder/path/(seed+suffix)
    pieces=reg['pieces']
    ar=c['g']['regionalArchipelago']
    # Stable labels on the inherited wet/dry raster, independent of the fine record threshold.
    grid=c['regionalGrid']
    w,h=grid['width'],grid['height']
    def raster(path,suffix):return np.fromfile(pref(path,suffix+'.f32'),'<f4').reshape(h,w)
    final=raster('i','')
    ablations={k:raster('j','-'+k) for k in ['prior','noWave','noVent','noFault','noLocal']}

    runs={k:dict(**describe(v>0),delta=overlap(v>0,final>0)) for k,v in ablations.items()}
    dry=final>0
    ids,areas=group(dry)
    cropped=set(np.r_[ids[0],ids[-1],ids[:,0],ids[:,-1]])
    parts=sparse.load_npz(pref('','.npz'))
    footprint=sparse.csr_matrix((np.ones(ids.size),(ids.ravel(),np.arange(ids.size))),shape=(len(areas)+1,ids.size))
    proj=(footprint@parts).tocsr()
    cols=np.fromfile(pref('i','.bin'),'<f8').reshape(-1,5)[32768:]
    assert np.allclose(proj.sum(1).A.ravel(),footprint@cols[:,0],rtol=0,atol=1e-9)
    recs={ids.flat[r['landRuns'][0][0]]:r for r in ar['islandRecords']}
    seas={v:s['waterCell'] for s in c['ad']['seas'] for v in s['eligibleIds']+s['transitIds']}
    vents=np.array(c['vent'])
    wet=np.asarray(m['open'],bool).reshape(h,w)
    shore=nd.binary_dilation(wet)
    inherited=np.asarray(c['inherited']).reshape(h,w)
    parent=group(inherited>0)[0].ravel()
    local=group(ablations['noLocal']>0)[0].ravel()
    lower=group(ablations['noWave']>0)[0].ravel()
    origins=macro(c['fields']['macroSeafloorFormField']['values'])
    faults=macro(e['winners'])
    terms={k:raster('j','-'+k).ravel() for k in ['fault','volcanic','wave']}
    def histogram(a):return [[int(k),int(v)] for k,v in sorted(Counter(a.tolist()).items())]
    # Replay every positive cone, including overlaps hidden by the strongest-vent index.
    incident=defaultdict(Counter)
    gross=np.zeros(w*h)
    for j,vent in enumerate(ar['sourceVents']):
        a=(vent['x']-grid['originX'])*8
        b0=(vent['y']-grid['originY'])*8
        rr=vent['radius']*8
        v,u=np.mgrid[max(0,int(np.ceil(b0-rr))):min(h,int(b0+rr)+1),max(0,int(np.ceil(a-rr))):min(w,int(a+rr)+1)]
        dist=np.hypot(u-a,v-b0)
        taper=np.minimum(1,np.hypot(np.minimum(u%8,8-u%8),np.minimum(v%8,8-v%8))/8/.3)
        mass=vent['rise']*np.maximum(0,1-(dist/rr)**2)*taper**2*(3-2*taper)
        gross[u+w*v]+=mass
        for label in np.unique(ids[v,u]):
            if not label:continue
            val=mass[ids[v,u]==label].sum()
            if val>1e-14:incident[label][j]+=val
    assert np.max(abs(gross-terms['volcanic']))<1e-7
    rows=[]
    for n,sl in enumerate(nd.find_objects(ids),1):
        y,x=np.where(ids[sl]==n)
        xy=x+sl[1].start+(y+sl[0].start)*w
        assert len(xy)==areas[n-1]
        # Only nonzero bilinear corners. A footprint is not a family assignment.
        u,v=xy%w,xy//w
        corner=u//8+grid['originX']+256*(grid['originY']+v//8)
        nodes=np.unique(np.r_[corner,corner[u%8!=0]+1,corner[v%8!=0]+256,corner[(u%8!=0)&(v%8!=0)]+257])
        rec=recs.get(n,{})
        if rec:assert rec['areaCells']==len(xy)
        idsV=histogram(vents[xy][(terms['volcanic'][xy]>0)&(vents[xy]>=0)])
        peaks=Counter()
        for j,l in incident[n].items():peaks[ar['sourceVents'][j]['parentPeakCell']]+=l
        source=proj.getrow(n)
        material=Counter()
        for j,f in zip(source.indices,source.data):
            name=pieces[j][0]
            material[name if not name.endswith('/A1') else name+'#'+str(j)]+=float(f)
        rowdata=dict(id=n,anchor=xy[0],cells=len(xy),edge=n in cropped,marine=shore.ravel()[xy].any(),
            center=[float(u.mean()/8+grid['originX']),float(v.mean()/8+grid['originY'])],
            record=rec.get('islandId'),portSea=seas.get(rec.get('islandId')),declared=rec.get('physicalOrigin',{}).get('mechanism'),
            material=material.most_common(),columns=cols[xy,1:].mean(0),bed=[inherited.ravel()[xy].min(),inherited.ravel()[xy].mean(),inherited.ravel()[xy].max()],
            floor=histogram(origins.ravel()[nodes]),fracture=histogram(faults.ravel()[nodes]),
            support=np.mean(np.array(fields['support'])[nodes]),peak=peaks.most_common(),vent=idsV,allVents=incident[n].most_common(),
            inherited=histogram(parent[xy]),noLocal=histogram(local[xy]),noWave=histogram(lower[xy]),
            terms={k:[a[xy].min(),a[xy].mean(),a[xy].max()] for k,a in terms.items()},
            drowned={k:(a.ravel()[xy]<=0).sum() for k,a in ablations.items()})
        rows.append(rowdata)
    marine=[r for r in rows if r['marine'] and not r['edge']]
    details[folder.name+seed]=marine
    groups=defaultdict(list)
    for r in marine:
        for j,_ in r['peak']:groups[str(j)].append(r['cells'])
    classes=defaultdict(list)
    for a,b in itertools.combinations(marine,2):
        def share(name):
            x,y=({i for i,w in r[name] if i!=0} for r in (a,b))
            return bool(x&y)
        x=[np.linalg.norm(np.subtract(a['center'],b['center']))]
        for r in (a,b):
            T,M,q,t=r['columns']
            x.extend([T,M/T,q,t,r['bed'][1],r['support'],*[v[1] for v in r['terms'].values()]])
        ratio=min(a['cells'],b['cells'])/max(a['cells'],b['cells'])
        same=[k for k in ('peak','material','inherited') if share(k)]
        for k in same:classes[k].append((x,ratio))
        if not same and a['peak'] and b['peak']:classes['control'].append((x,ratio))
    # Nearest disjoint-source control, with replacement. Match without using area.
    match={}
    pool=classes['control']
    case=classes['peak']
    if case and pool:
        X=np.array([v for v,r in case+pool])
        u,v=np.split(X[:,1:],2,axis=1)
        X=np.c_[X[:,0],np.minimum(u,v),np.maximum(u,v)]
        sd=X.std(0)
        X/=np.where(sd>0,sd,1)
        d,j=cKDTree(X[len(case):]).query(X[:len(case)])
        match=dict(shared=summary([r for x,r in case]),control=summary([pool[t][1] for t in j]),
                   distance=summary(d),distinct=len(set(j)))
    return dict(count=len(marine),sizes=summary([r['cells'] for r in marine]),groups=groups,
        margin=sum(r['columns'][3]>0 for r in marine),
        submergedWithoutVents=sum(r['drowned']['noVent']==r['cells'] for r in marine),
        incidence={k:len(v) for k,v in classes.items()},match=match,ablations=runs)

def negative(reg,fields,z,c,s,stream):
    links=read(D/(stream+s+'-pairs.json'))
    pieces=reg['pieces']
    p=np.load(D/'observed.npz')['p']
    selected={}
    for a,b,x,y,g,cross in links:
        assert p[x]==p[y]==g>=0 and x==pieces[a][1] and y==pieces[b][1]
        assert abs(x-y)==360 or (x//360==y//360 and (x-y)%360 in (1,359))
        assert cross==(pieces[a][0]!=pieces[b][0])
        assert a not in selected and b not in selected
        selected[a]=b
        selected[b]=a
    dom=np.array([max(cell,key=lambda v:v[1])[0] for cell in reg['cells']])
    land=group(z>0)[0].ravel()
    checks=Counter()
    for i,a in enumerate(dom):
        if pieces[a][2]!='core':continue
        for j in [i+1,i+256]:
            if j>=32768 or j==i+1 and j%256==0:continue
            b=dom[j]
            if a==b or pieces[b][2]!='core' or selected.get(a)==b:continue
            checks['neighbors']+=1
            if fields['owners'][i]==fields['owners'][j]:checks['samePlate']+=1
            if land[i] and land[i]==land[j]:checks['sameLand']+=1
            if reg['profiles'][str(pieces[a][1])][0]==reg['profiles'][str(pieces[b][1])][0]:checks['sameType']+=1
            if pieces[a][0]!=pieces[b][0]:checks['differentDonors']+=1
    for route in c['g']['marineRouteGeometry']:
        cells=[leg[side+'LandCellIndex'] for leg in route['legs'] for side in ['from','to']]
        endpoints={dom[j] for j in cells if 0<=j<32768}
        checks['sameRoute']+=sum(selected.get(a)!=b for a,b in itertools.combinations(endpoints,2))
    return dict(checks)
def full(folder,s,fields,stream,kind):
    def load(name,part='i'):return read(folder/part/(s+'-'+name+'.json'))
    res=load('result')
    reg=read(folder/(s+'-registry.json'))
    c=load('capture','j')
    e=load('experiment','j')
    m=load('maps')
    z=macro(m['final'])
    q=macro(m['q'])
    assert np.array_equal(q,macro(fields['q'])) and np.array_equal(m['pre'],fields['pre'])
    record={k:res.get(k) for k in ('version','geography','strict','imported','status','phase','publication','routes',
        'rivers','mountains','waterLinks','volcanic','origins','post','final','ledger','regional','abrasion','riverDigest')}
    a=res['admission']
    ext=regional(folder,s,c,m,e,reg,fields)
    assert ext['count']==a['extent']['emergent']
    ev=load('evidence')
    assert ev['version']==res['version'] and bool(ev['replayHash'])==res['strict']
    margin=macro([sum(w for j,w in cell if reg['pieces'][j][2]=='margin') for cell in reg['cells']])
    record.update(forms=morphology(z>0,min(819,patch(z>0))),sea=summary(z[z<=0]),mountain=summary(z[z>0]),
         dryCore=q[z>0].sum(),dryMargin=margin[z>0].sum(),margin=margin.sum(),mixed=(margin>0).sum(),
         islands=ext,drainage=c['finalDrainage']['summary'],corePatch=patch((q>.5)&(z>0)),
         land=describe(z>0),admission={k:a[k] for k in ['extent','shaped','landed','connected','reasons','eligible']},
         passages=len(a['passages']),seas=len(a['seas']),trials=e['trials'],evidence=ev)
    if kind=='pairs':record['negative']=negative(reg,fields,z,c,s,stream)
    return record

def study(i,stream):
    s=str(keys[i]['seed'])
    stocks=read(D/(stream+s+'-stocks.json'))
    print(s,stream,flush=True)
    obs={}
    for kind in ['J','pairs','null']:
        folder=D/(stream+'-'+kind)
        f=read(folder/(s+'-field.json'))
        pre=read(folder/(s+'-pre.json'))
        cols=np.array(read(folder/(s+'-input.json'))['columns'])
        u=macro(f['pre'])
        q=macro(f['q'])
        row=dict(input=pre,T=summary(cols[:,0]),rho=summary(cols[:,1]),core=describe(q>.5),
                 land=describe(u>0),dryPatch=patch((u>0)&(q>.5)),support=summary(f['support']))
        if kind=='J':
            control=f
            base=u
        else:
            assert all(control[k]==f[k] for k in ('q','owners'))
            row['delta']=dict(pre=overlap(base>0,u>0),bed=overlap(macro(control['bed'])>0,macro(f['bed'])>0),
                 changed={k:int(np.count_nonzero(macro(f[k])!=macro(control[k]))) for k in ('B','support','rise','q')})
        if '--pre' not in sys.argv and (folder/'i'/(s+'-evidence.json')).exists():
            row['world']=full(folder,s,f,stream,kind)
        obs[kind]=row
    stocks['runs']=obs
    return stocks
keys=read(root/'keys.json')
details={}
out=[]
for i in range(6):
    if (D/'historical-null'/(str(keys[i]['seed'])+'-pre.json')).exists():
        out.append(study(i,'historical'))
if (D/'causal-null'/(str(keys[0]['seed'])+'-pre.json')).exists():out.append(study(0,'causal'))
assert len(out)==7
(D/('pre.json' if '--pre' in sys.argv else 'comparison.json')).write_text(json.dumps(out,default=encode,allow_nan=False,indent=1)+'\n')
if details:(D/'footprints.json.gz').write_bytes(gzip.compress(json.dumps(details,default=encode,allow_nan=False,separators=(',',':')).encode(),mtime=0))
