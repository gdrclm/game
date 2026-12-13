"""Read-only intersections. IDs in sparse matrices follow the exact I registry."""
import json,gzip,sys,itertools
from collections import defaultdict,Counter
from pathlib import Path
import numpy as np
from scipy import ndimage as nd,sparse
root=Path(__file__).resolve().parent
sys.path[:0]=[str(root.parent/'mainland'),str(root.parent/'bounded')]
from forms import measure,aligned
from source import S,b,catalog
D=Path(sys.argv[1])
def read(p):return json.loads(Path(p).read_bytes())
def macro(x):return np.array(x).reshape(128,256)
def encode(x):return x.item() if isinstance(x,np.generic) else x.tolist()
def dump(k,x):
    payload=json.dumps(x,default=encode,allow_nan=False,separators=(',',':')).encode()
    (root/(k+'.json.gz')).write_bytes(gzip.compress(payload,mtime=0))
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
def bounds(mask,q,upper):
    out=[]
    for info,b in measure(mask):
        patches=[]
        for layer in (q,upper):
            x=b&(layer>.5)
            patches.append([x.sum(),patch(x),2*patch(x)>=b.sum()])
        out.append(dict(anchor=info['anchor'],land=info['area'],edge=info['border'],bounds=patches))
    return out
def process(z,q,upper):
    land=z>0
    return dict(**describe(land),coreDry=(land&(q>.5)).sum(),oceanDry=(land&(upper<=.5)).sum(),
        corePatch=patch(land&(q>.5)),z=[z.min(),z.mean(),z.max()],inlandWater=nd.binary_fill_holes(land).sum()-land.sum(),
        bodies=bounds(land,q,upper))
def measures(x,seed,k,ref,ridges):
    # Include the largest even when every body is below the admission size.
    rows=[]
    for info,mask in measure(x,min(819,max(1,patch(x)))):
        y,u=np.where(mask)
        t=np.deg2rad(info['orientation'])
        a=(u-u.mean())*np.cos(t)+(y-y.mean())*np.sin(t)
        info.update(skew=float(np.mean(a**3)/max(a.std()**3,1e-10)),length=np.ptp(a)+1,
            inradius=nd.distance_transform_edt(np.pad(mask,1)).max(),
            necks=[group(nd.binary_erosion(mask,iterations=n))[1].size for n in (1,2,4)],
            verticalStd=ref[mask].std(),ridges=Counter(ridges[mask].tolist()).most_common())
        rows.append(info)
        if k=='final':pool.append((seed,info,aligned((info,mask),32)))
    return rows

def study(row):
    seed=str(row['seed'])
    pref=lambda path,suffix: D/path/(seed+suffix)
    I=lambda suffix:read(pref('i',suffix))
    J=lambda suffix:read(pref('jr/i',suffix))
    fine=lambda suffix:read(pref('jr/j',suffix))
    st=read(pref('j','-stages.json'))
    reg=read(pref('','-registry.json'))
    m=J('-maps.json')
    c=fine('-capture.json')
    res=J('-result.json')
    e=fine('-experiment.json')
    g=c['g']
    ar=g['regionalArchipelago']
    tect=c['tectonic']
    ridges=macro(fine('-ridge.json')['w'])
    ledger=json.load(gzip.open(pref('jr/i','.json.gz')))
    reach=ledger['rows']
    q=macro(m['q'])
    pieces=reg['pieces']
    owners=reg['owners']
    owner=np.array([-1 if p[0].endswith('/A1') else owners.index(p[0]) for p in pieces])
    margin=np.array([p[2]=='margin' for p in pieces])
    upper=q+macro([sum(w for p,w in cell if margin[p]) for cell in reg['cells']])
    def contributions(cell):
        a=Counter()
        for i,v in cell:a[owner[i]]+=v
        return a.most_common(1)[0][0]
    dominant=macro([contributions(cell) for cell in reg['cells']])
    z={k:macro(v) for k,v in st['fields'].items()}
    assert np.array_equal(z['pre'],macro(m['pre']))
    z.update(post=macro(m['post']),prior=macro(I('-maps.json')['final']),final=macro(m['final']))
    z['unloadedReference']=macro(m['B'])-st['info']['stages']['inherited']['level']
    stages={k:process(v,q,upper) for k,v in z.items()}
    for b,r,u in zip(stages['final']['bodies'],sorted(res['publication']['bodies'],key=lambda x:-x['landCells']),
                     sorted(res['publication']['upper'],key=lambda x:-x['landCells']),strict=True):
        assert b['anchor']==r['anchorCell'] and [x[1] for x in b['bounds']]==[p['largestContinentalPatchCells'] for p in (r,u)]
    chain='inherited contact exchange arcs hotSignals pre post final'.split()
    steps={k:overlap(z[h]>0,z[k]>0) for h,k in zip(chain,chain[1:])}
    effects={k:overlap(z['pre']>0,v>0) for k,v in z.items()}
    effects['regional']=overlap(z['prior']>0,z['final']>0)
    forms={k:measures(v>0,seed,k,v,ridges) for k,v in z.items() if k in chain}
    forms['core']=measures(q>.5,seed,'core',q,ridges)
    initial=[]
    for a in row['origins']:
        key=a['key']
        mask=dominant==owners.index(key) if key in owners else np.zeros(q.shape,bool)
        initial.append(dict(id=key,original=a['area']/S**2,cropped=a['crop']/S**2,visible=a['visible']/S**2,
            dominant=describe(mask),dry={k:(mask&(z[k]>0)).sum() for k in chain}))
    sources[seed]=initial
    finals=z['final']
    # Stable labels on the inherited wet/dry raster, independent of the fine record threshold.
    grid=c['regionalGrid']
    w,h=grid['width'],grid['height']
    def raster(path,suffix):return np.fromfile(pref(path,suffix+'.f32'),'<f4').reshape(h,w)
    final=raster('jr/i','')
    ablations={k:raster('jr/j','-'+k) for k in ['prior','noWave','noVent','noFault','noLocal']}
    assert np.array_equal(ablations['prior'],raster('i',''))
    runs={k:dict(**describe(v>0),delta=overlap(v>0,final>0)) for k,v in ablations.items()}
    dry=final>0
    ids,areas=group(dry)
    cropped=set(np.r_[ids[0],ids[-1],ids[:,0],ids[:,-1]])
    parts=sparse.load_npz(pref('j','.npz'))
    footprint=sparse.csr_matrix((np.ones(ids.size),(ids.ravel(),np.arange(ids.size))),shape=(len(areas)+1,ids.size))
    proj=(footprint@parts).tocsr()
    cols=np.fromfile(pref('jr/i','.bin'),'<f8').reshape(-1,5)[32768:]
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
    terms={k:raster('jr/j','-'+k).ravel() for k in ['fault','volcanic','wave']}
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
            floor=histogram(origins.ravel()[nodes]),ridge=histogram(ridges.ravel()[nodes]),fracture=histogram(faults.ravel()[nodes]),
            tectonic=np.mean(np.array(st['all']['motion'])[nodes]),peak=peaks.most_common(),vent=idsV,allVents=incident[n].most_common(),
            inherited=histogram(parent[xy]),noLocal=histogram(local[xy]),noWave=histogram(lower[xy]),
            terms={k:[a[xy].min(),a[xy].mean(),a[xy].max()] for k,a in terms.items()},
            drowned={k:(a.ravel()[xy]<=0).sum() for k,a in ablations.items()})
        rows.append(rowdata)
    islands[seed]=dict(bodies=rows,vents=ar['sourceVents'],peaks=ar['sourcePeaks'],fracture=reach,
        ridges=tect['ridgeDirectionField']['ridgeLines'],grid=grid)
    marine=[r for r in rows if r['marine'] and not r['edge']]
    families=defaultdict(list)
    for r in marine:
        for j,k in r['peak']:families[j].append(r['cells'])
    def summary(s):return None if not s else [len(s),np.min(s),np.median(s),np.max(s)]
    pairs=defaultdict(list)
    for a,b in itertools.combinations(marine,2):
        x,y=({i for i,k in r['peak']} for r in (a,b))
        if not x or not y:continue
        pairs['shared' if x&y else 'disjoint'].append([min(a['cells'],b['cells'])/max(a['cells'],b['cells']),np.linalg.norm(np.subtract(a['center'],b['center']))])
    def water(a):
        return dict(n=len(a),dry=sum(int(finals.flat[i]>0) for i in a),
            floor=histogram(origins.ravel()[a]),wet={k:int((z[k].ravel()[a]<=0).sum()) for k in chain})
    def transect(p):
        if 'restrictedVertices' not in p:return water(p['restrictedCellIndices'])
        a=np.array(p['restrictedVertices'])-32768
        assert min(a)>=0 and not dry.ravel()[a].any()
        return dict(vertices=p['restrictedVertices'],wetInherited=(inherited.ravel()[a]<=0).sum(),wet={k:(v.ravel()[a]<=0).sum() for k,v in ablations.items()})
    passages={p['passageId']:transect(p) for t in ['islandPassages','coastalInletPassages'] for p in c['graph'].get(t,[])}
    dr=c['finalDrainage']
    down=np.array(dr['downstreamCellIndices'])
    idx=np.where(down>=0)[0]
    dz=finals.ravel()[idx]-finals.ravel()[down[idx]]
    assert min(dz)>0
    # Save aligned diagnostic colour planes for the atlas, never read by generation.
    np.savez(pref('j','-masks.npz'),dominant=dominant,upper=upper,ridges=ridges)
    windows={k:dict(flip=overlap(z[h]>0,z[k]>0),deltaMax=abs(z[k]-z[h]).max(),
        rms=np.sqrt(np.mean((z[k]-z[h])**2))) for k,h in [('localHomogeneous','inherited'),('localFixed','pre'),('localResponse','pre')]}
    return dict(local=windows,info=st['info'],core=describe(q>.5),upper=describe(upper>.5),origins=len(initial),
        maxSource=[max(a[k] for a in initial) for k in ['original','cropped','visible']],
        stages=stages,forms=forms,steps=steps,effects=effects,trials=e['trials'],fine=runs,
        size=summary([r['cells'] for r in marine]),peaks={k:summary(v) for k,v in families.items()},
        pairs={k:[summary(x) for x in zip(*v)] for k,v in pairs.items()},
        passages=passages,drainage=[len(idx),min(dz)],floor=histogram(origins.ravel()),
        integrated={k:v for k,v in res.items() if k not in ['scores','admission']},prior=I('-result.json')['geography'])
db=catalog(D)
catalogue={r['id']:db['bodies'][r['id']]['area']/S**2 for r in b.OBS['donors']}
pool=[];islands={};sources={}
summaryRows={}
for row in read(root.parent/'bounded/native/results.json')['rows'][:6]:
    key=str(row['seed'])
    summaryRows[key]=study(row)
    print(key,summaryRows[key]['size'],flush=True)
cross=[]
for (s,a,u),(t,b,v) in itertools.combinations(pool,2):
    if s==t:continue
    shared=max(len(u&v),len(u&{-x for x in v}))
    cross.append([s,a['anchor'],t,b['anchor'],shared/(len(u)+len(v)-shared)])
dump('islands',islands)
dump('sources',sources)
(root/'ledger.json').write_text(json.dumps(dict(worlds=summaryRows,cross=cross,catalogue=catalogue),default=encode,allow_nan=False,indent=1)+'\n')
