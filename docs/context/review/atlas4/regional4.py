"""Local metric and independent shoreline measurements for complete regional components."""
import json
import sys
import subprocess
from pathlib import Path
from collections import Counter
import numpy as np
from settings import HERE
from tiles import surface, components, LIMIT, N, digest
from proof4 import read, Planet, load, fingerprint
from region import refine
from sampling4 import Sampling, adjacent


def unfold(p,body,anchor):
    """Integer local chart plus a one-parent collar. Do not cut through a component."""
    coords={anchor:(0,0,1)}
    used={(0,0):anchor}
    todo=[anchor]
    crosses=False
    for u in todo:
        x,y,sign=coords[u]
        for j,(dx,dy) in enumerate([(1,0),(-1,0),(0,1),(0,-1)]):
            v=int(p.neighbors[u,j])
            turn=j>=2 and v//256==u//256
            crosses|=turn or abs(v%256-u%256)>1
            X,Y=x+sign*dx,y+sign*dy
            entry=(X,Y,-sign if turn else sign)
            if (v in coords and coords[v]!=entry) or used.get((X,Y),v)!=v:
                return None
            if v not in coords and body[v]==anchor:
                todo.append(v)
            coords[v]=entry
            used[X,Y]=v
    assert len(todo)==np.count_nonzero(body==anchor)
    return coords,crosses


def measure(p,t,x,nb,a,manifest,sampling=None):
    group=np.flatnonzero(t.body==a)
    if sampling is None and np.any(t.tokens[t.start[group]]<0):
        return 'mixed'
    result=unfold(p,t.body,a)
    if result is None:
        return 'curvature'
    coords,cross=result
    limits=np.array(list(coords.values()))[:,:2]
    base=limits.min(0)
    width,height=map(int,(limits.max(0)-base+1)*8)
    local=[]
    source=[]
    # Only points required by the raster contract (land and its exact water faces).
    for u,(dx,dy,sign) in coords.items():
        i,j=dx-base[0],dy-base[1]
        q=np.arange(64) if sign>0 else np.arange(63,-1,-1)
        local.append((8*j+q//8)*width+8*i+q%8)
        source.append(np.arange(64)+u*64)
    keys=np.concatenate(source)
    slots=np.concatenate(local)
    assert np.unique(keys).size==np.unique(slots).size==len(slots)
    cells=slots[t.body[keys//64]==a]
    cells.sort()
    points=np.unique(np.r_[cells,cells-width,cells+width,cells-1,cells+1])
    index=np.argsort(slots)
    ix=index[np.searchsorted(slots[index],points)]
    assert np.array_equal(slots[ix],points)
    refs=keys[ix]
    # A complete reversal at the chart rim must respect every fine physical face.
    directions=np.array([1,-1,width,-width])
    center=np.searchsorted(points,cells)
    neighbors=np.searchsorted(points,cells[:,None]+directions)
    if sampling is None:
        addr=t.address(refs)
        expected=nb[addr[center]-np.sum(t.tokens<0)]
        v=t.z[addr]
    else:
        expected=adjacent(p,refs[center])
        v=sampling.get(refs)
    assert np.array_equal(np.sort(refs[neighbors],axis=1),np.sort(expected,axis=1))
    z=v[center]
    other=v[neighbors]
    assert np.all(z>0) and np.array_equal(v>0,np.isin(points,cells))
    coast=np.nonzero(other<=0)
    edges=np.column_stack([cells[coast[0]],points[neighbors[coast]]])
    depth=-other[coast]
    assert len(edges) and len(cells)==64*len(group)
    peak=int(cells[np.argmax(z)])
    def avg(v):
        return dict(min=float(v.min()),mean=float(v.mean()),max=float(v.max()))
    grid=dict(originX=0,originY=0,width=width,height=height,subdivision=8)
    row=dict(islandId=manifest+'/'+str(a),areaCells=len(cells),areaMacroCellUnits=len(group),
        anchor=dict(x=peak%width/8,y=peak//width/8),
        centroid=dict(x=float((cells%width).mean()/8),y=float((cells//width).mean()/8)),
        elevation=avg(z),meanSlopePerMacroCell=float(8*np.max(abs(z[:,None]-other),axis=1).mean()),
        shoreLengthMacroCellUnits=len(edges)/8,nearshoreDepth=avg(depth),shoreEdges=edges.tolist())
    return dict(row=row,grid=grid,cells=cells.tolist(),slots=points.tolist(),values=v.tolist(),
                sources=refs.tolist(),source=digest(points,refs,v),fold=cross)


def test(p,y,s,extended=False):
    cert=read(y/'joint'/f'{s}-proof.json')
    m,x,o=load(p,y,s,pinned=cert['identity'])
    t=surface(p,x,o)
    nb=refine(p,x)['neighbors'].reshape(-1,4)
    manifest=fingerprint(m)
    samples=[]
    blocked={}
    observed={}
    sampler=Sampling(p,x,t) if extended else None
    for u in np.flatnonzero((t.sizes>0)&(t.sizes<LIMIT)):
        row=measure(p,t,x,nb,int(u),manifest,sampler)
        if extended:
            ids=(64*np.flatnonzero(t.body==u)[:,None]+np.arange(64)).ravel()
            check=observed[str(u)]=sampler.footprint(ids)
            if isinstance(row,dict):
                a=row['row']
                assert check['shore']==len(a['shoreEdges']) and check['cells']==a['areaCells']
                assert np.isclose(check['meanSlope'],a['meanSlopePerMacroCell'],rtol=1e-14)
                for k,v in [('depth','nearshoreDepth'),('elevation','elevation')]:
                    for agg in ('min','mean','max'):
                        assert np.isclose(check[k][agg],a[v][agg],rtol=1e-14)
        if isinstance(row,str):
            blocked[str(u)]=row
        else:
            samples.append(row)
    data=json.dumps(dict(rows=samples,manifest=manifest),allow_nan=False,separators=(',',':'))
    js=json.loads(subprocess.check_output(['node',HERE/'regional4.cjs'],input=data.encode()))
    assert js['checked']==len(samples)
    result=dict(seed=s,origin=manifest,certified=js,unavailable=blocked,causes=dict(Counter(blocked.values())),
                retained=int(np.sum((t.sizes>0)&(t.sizes<LIMIT))),acrossSeam=sum(r['fold'] for r in samples),
                surface=fingerprint([q['source'] for q in samples]),phase2Export=None)
    if extended:
        result.update(physical=len(observed),physicalHash=fingerprint(observed),
             curvature={k:observed[k] for k in blocked},reconstructedParents=len(sampler.ids),
             mixedElevation=digest(sampler.parents,sampler.values))
    return result


if __name__=='__main__':
    p=Planet()
    extend='--local' in sys.argv
    print(json.dumps([test(p,Path(sys.argv[1]),int(s),extend)
                     for s in sys.argv[2:] if s!='--local'],indent=1,allow_nan=False))
