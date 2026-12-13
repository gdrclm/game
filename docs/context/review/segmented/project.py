"""Exact projection on disjoint dual areas. H source order is part of the proof."""
import sys
import json
from hashlib import sha256
from pathlib import Path
import numpy as np
import shapely as sh
from scipy.sparse import csr_matrix

R=Path(__file__).resolve().parent
sys.path.insert(0,str(R.parent/'bounded'))
from native import generate
from source import S,catalog

def project(folder,archives,index,observe=None):
    row=json.loads((R.parent/'bounded/results.json').read_text())['rows'][index]
    root=json.loads((R.parent/'local-material/registry.json').read_text())[index]
    seed=str(row['seed'])
    dest=folder/'i'
    grid=json.loads((dest/(seed+'-grid.json')).read_text())
    geom,_,info=generate(row['key'],catalog(archives))
    raw=(folder/(seed+'-registry.json')).read_bytes()
    assert sha256(raw).hexdigest()==root['registry']
    src=json.loads(raw)
    assert info['hash']==src['source']
    for p,r in zip(geom,src['pieces'],strict=True):
        assert sha256(p.polygon.wkb).hexdigest()==r[-1]
    polygons=np.array([p.polygon for p in geom])
    tree=sh.STRtree(polygons)
    samples=np.array([src['profiles'][str(r[1])][1]+[float(r[2]=='core'),float(r[2]=='margin')] for r in src['pieces']])
    w,h=grid['width'],grid['height']
    step=grid['subdivision']
    assert step==8 and (w-1)%step==(h-1)%step==0
    ox,oy=grid['originX'],grid['originY']
    x0,y0=(ox-127.5)*S,(63.5-oy)*S
    x1,y1=x0+(w-1)*S/step,y0-(h-1)*S/step
    # Keep a half or three quarters of macro columns intersecting the boundary.
    y,x=np.indices((128,256))
    x,y=(x.ravel()-127.5)*S,(63.5-y.ravel())*S
    macro=sh.difference(sh.box(x-S/2,y-S/2,x+S/2,y+S/2),sh.box(x0,y1,x1,y0))
    total=np.zeros(len(geom))
    digest=sha256()
    repaired=[]
    def clip(boxes):
        area=sh.area(boxes)/S**2
        i,j=tree.query(boxes)
        a=sh.area(sh.intersection(boxes[i],polygons[j]))/S**2
        # GEOS floating overlay can report an entire box for a near-zero
        # sliver. Only recompute failed partitions on a common precision grid.
        bad=np.flatnonzero(abs(np.bincount(i,a,minlength=len(area))-area)>=1e-10)
        for k in bad:
            ix=np.flatnonzero(i==k)
            repaired.append([len(output) if len(area)!=32768 else 0,int(k),float(a[ix].sum()),float(area[k]),
                [[int(t),polygons[t].area/S**2,float(v)] for t,v in zip(j[ix],a[ix])]])
            a[ix]=sh.area(sh.intersection(boxes[k],polygons[j[ix]],grid_size=1e-12*S))/S**2
        active=a>0
        mat=csr_matrix((a[active],(i[active],j[active])),shape=(len(area),len(geom)))
        actual=np.asarray(mat.sum(1)).ravel()
        if np.max(abs(actual-area))>=1e-10:
            k=np.argmax(abs(actual-area))
            print("cell",boxes[k],actual[k],area[k],[(t,polygons[t].is_valid,sh.area(sh.intersection(boxes[k],polygons[t]))/S**2) for t in j[i==k]][:24])
            raise AssertionError
        total[:]+=np.asarray(mat.sum(0)).ravel()
        for v in [mat.indptr,mat.indices,mat.data]:
            digest.update(v.tobytes())
        if observe is not None: observe(mat)
        cols=(mat@samples)/np.where(actual>0,actual,1)[:,None]
        return np.column_stack([area,cols[:,:12:2].sum(1),cols[:,1:12:2].sum(1),cols[:,12:]])
    output=[clip(macro)]
    for start in range(0,h,32):
        i=np.arange(w*start,w*min(start+32,h))
        u,v=i%w,i//w
        a,b=x0+u*S/step,y0-v*S/step
        r=S/(step*2)
        box=sh.box(np.where(u==0,x0,a-r),np.where(v==h-1,y1,b-r),
                   np.where(u==w-1,x1,a+r),np.where(v==0,y0,b+r))
        output.append(clip(box))
    result=np.vstack(output).astype('<f8')
    # Snap only exact dyadic quadrature weights, never material fractions.
    assert np.max(abs(result[:,0]*256-np.rint(result[:,0]*256)))<1e-8
    result[:,0]=np.rint(result[:,0]*256)/256
    assert result[:,0].sum()==32768
    original=sh.area(polygons)/S**2
    delta=np.max(abs(total-original))
    balance=abs((total-original)@samples)/np.maximum(1,original@samples)
    assert delta<1e-8 and max(balance)<1e-10
    result.tofile(dest/(seed+'.bin'))
    proof=dict(precisionRetry=repaired,grid=grid,registry=root['registry'],hash=sha256(result.tobytes()).hexdigest(),
               intersections=digest.hexdigest(),maxPieceAreaError=delta,layerErrors=balance.tolist(),
               macro=result[:32768,0].sum(),fine=result[32768:,0].sum())
    (dest/(seed+'-proof.json')).write_text(json.dumps(proof))
    print(seed,delta,proof['fine'],flush=True)

if __name__=='__main__':
    project(Path(sys.argv[1]),Path(sys.argv[2]),int(sys.argv[3]))
