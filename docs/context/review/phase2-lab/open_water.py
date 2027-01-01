"""Coincident movement on mixed water cells before ports, routes, or weather risk."""
from pathlib import Path
import json
import sys
import numpy as np
from sphere import Planet,N
from tiles import surface,components
from roots import snapshot,fingerprint
from water_support import read_geometry
from approach_run import contraction
from ledger5 import content
from simulation import save,emit,DAY

VERSION='wet-neighbor-1'
BITS=np.unpackbits(np.arange(256,dtype=np.uint8)[:,None],axis=1).sum(1).astype(np.int32)


def passage(w,neighbors,fine):
    if (w.dtype!=bool or w.ndim!=2 or len(w)==0 or not w.shape[1] or neighbors.ndim!=2
            or neighbors.shape[0]!=w.shape[1] or neighbors.dtype.kind not in 'iu'
            or (neighbors<0).any() or (neighbors>=w.shape[1]).any() or
            (neighbors==np.arange(w.shape[1])[:,None]).any() or
            fine.shape!=(w.shape[1],) or fine.dtype!=bool):
        raise ValueError('malformed time, topology or refinement')
    together=np.zeros_like(w)
    for col in neighbors.T:
        together|=w[:,col]
    return w,w&(together|fine),w&together


def fixtures():
    neighbors=np.array([[1],[0]])
    fine=np.zeros(2,dtype=bool)
    isolated=np.array([[1,0],[0,1]],bool)
    a,b,c=passage(isolated,neighbors,fine)
    assert a.sum()==2 and not b.any() and not c.any()
    fine[1]=True
    _,b,c=passage(isolated,neighbors,fine)
    assert b.sum()==1 and b[1,1] and not c.any()
    aligned=np.array([[1,1],[0,0]],bool)
    _,b,c=passage(aligned,neighbors,fine)
    assert b.sum()==c.sum()==2 and not (b^aligned).any()
    assert np.array_equal(isolated.sum(0),aligned.sum(0))
    line=np.array([[1,1],[0,2],[1,1]])
    assert components(np.array([1,0,1],bool),np.arange(2),np.arange(1,3)).tolist()==[0,-1,2]
    assert not passage(np.array([[1,0,1]],bool),line,np.zeros(3,bool))[1].any()
    assert passage(np.ones((1,3),bool),line,np.zeros(3,bool))[1].all()
    for bad in (np.array([[1],[-1]]),np.array([[1],[1]]),np.array([[2],[0]])):
        try:
            passage(isolated,bad,fine)
        except ValueError:
            continue
        raise AssertionError('bad neighbor accepted')


def check_sample(t,p,wet,can,across):
    w=wet[t.parent]
    ok=w[t.i]&w[t.j]
    a,b=t.i[ok],t.j[ok]
    real=np.bincount(np.r_[a,b],minlength=len(w))>0
    assert np.array_equal(real,can[t.parent])
    u,v=t.parent[a],t.parent[b]
    assert np.array_equal(np.bincount(np.r_[u[u!=v],v[u!=v]],minlength=N)>0,across)
    macro=components(wet,p.i,p.j)
    micro=components(w,t.i,t.j)
    pair=np.unique(macro[t.parent[w]].astype(np.int64)*len(w)+micro[w])
    assert len(pair)==len(np.unique(micro[w]))==len(np.unique(macro[wet]))
    sizes=np.bincount(macro[wet],minlength=N)
    return dict(components=len(pair),largest=int(sizes.max()),parentCells=int(wet.sum()),
                traversable=int(real.sum()),mixedEdges=len(a))


def physical(p,x,clock,sea,n,t):
    """Return quarters in integer cell-steps. Contact windows are recoverable bit for bit."""
    if not (clock.dtype==np.uint8 and clock.shape==(4*n,6,N//8) and n>0 and
            np.array_equal(sea,components(x['z']<=0,p.i,p.j))):
        raise ValueError('missing or displaced water cells')
    contraction(t,p)
    fine=np.bincount(t.parent,minlength=N)==64
    assert np.array_equal(np.flatnonzero(fine),np.sort(x['fineIds']))
    water=sea>=0
    packed=clock[:,2]
    windows=np.unpackbits(packed,axis=1,bitorder='little').astype(bool)
    if windows[:,~water].any() or np.any(packed&~clock[:,0]):
        raise ValueError('open beyond liquid and warmth')
    arrays=dict(sea=sea,fine=fine,window=packed)
    names=['liquid','neighbor','cross']
    samples=[]
    for j in range(4):
        fields=passage(windows[j*n:(j+1)*n],p.neighbors,fine)
        for k,value in zip(names,fields,strict=True):
            arrays.setdefault(k,[]).append(value.sum(0,dtype=np.int32))
        samples.append(check_sample(t,p,*(a[-1] for a in fields)))
    for k in names:
        arrays[k]=np.stack(arrays[k])
    assert np.all(arrays['cross']<=arrays['neighbor']) and np.all(arrays['neighbor']<=arrays['liquid'])
    # Unique pairs. Corner double faces of the same two cells are not two options.
    edges=np.unique(p.i.astype(np.int64)*N+p.j)
    i,j=np.divmod(edges,N)
    ok=water[i]&water[j]
    i,j=i[ok],j[ok]
    assert np.array_equal(sea[i],sea[j])
    seam=np.isin(edges[ok],p.i[p.seam].astype(np.int64)*N+p.j[p.seam])
    arrays.update(i=i,j=j,seam=seam)
    seen=np.zeros((4,N),dtype=np.int32)
    fields=[]
    for k in range(4):
        col=np.packbits(windows[k*n:(k+1)*n],axis=0,bitorder='little').T.copy()
        match=col[i]&col[j]
        # Independently reassemble per-cell cross-parent availability using edge windows.
        adjacent=np.zeros_like(col)
        np.bitwise_or.at(adjacent,i,match)
        np.bitwise_or.at(adjacent,j,match)
        seen[k]=BITS[adjacent].sum(1)
        fields.append(BITS[match].sum(1,dtype=np.int32))
    assert np.array_equal(seen,arrays['cross'])
    arrays['shared']=np.stack(fields)
    rows=[]
    for anchor in np.unique(sea[water]):
        here=sea==anchor
        count=int(here.sum())
        r=dict(seaRegionId='sea_'+str(anchor),areaM2=count*p.area,cells=count,
               denominatorSteps=4*n*count)
        for name in names:
            r[name]=arrays[name][:,here].sum(1).tolist()
        r['navigability']=sum(r['neighbor'])/r['denominatorSteps']
        assert 0<=r['navigability']<=1
        rows.append(r)
    return arrays,rows,samples


def measure(p,q,out,s):
    from roots import CONFIRMED
    m,x,obs,w,clock=snapshot(p,q,s,tick=True)
    data,coord=read_geometry(q,s)
    n=m['steps']
    t=surface(p,x,obs)
    a,rows,samples=physical(p,x,clock,coord['sea'],n,t)
    if {r['seaRegionId'] for r in rows}!={r['seaRegionId'] for r in data['groups']['seaRegions']}:
        raise ValueError('unmatched basin')
    dt=90*DAY/n
    warm=np.unpackbits(clock[:,0],axis=1,bitorder='little').reshape(4,n,N).sum(1)
    assert np.allclose(warm*dt,w['warmSeconds'][8:],rtol=1.e-12,atol=1.e-6)
    assert np.array_equal(np.unpackbits(a['window'][n-1::n],axis=1,bitorder='little'),obs['open'][8:]>0)
    cert=CONFIRMED[s]
    payload=dict(version=VERSION,seed=s,physical=cert['origin'],clock=cert['ledger'],steps=n,dt=dt,
                 address=data['coordinates'],fields=content(a),seas=rows,samples=samples)
    save(out/f'{s}-motion.npz',**a)
    emit(out/f'{s}-motion.json',payload)
    i,j=a['i'],a['j']
    bounds=np.minimum(a['liquid'][:,i],a['liquid'][:,j])
    delta=bounds-a['shared']
    assert (delta>=0).all()
    return dict(seed=s,origin=cert['origin'],receipt=fingerprint(payload),seaCount=len(rows),
                single=sum(r['cells']==1 for r in rows),closed=sum(r['navigability']==0 for r in rows),
                steps=n,capacity=sum(r['denominatorSteps'] for r in rows),
                **{k:int(a[k].sum()) for k in ('liquid','neighbor','cross','shared')},
                ocean=next(r for r in rows if r['seaRegionId']=='sea_'+str(t.ocean)),
                affected=int((delta>0).sum()),difference=int(delta.sum()),edges=len(i),
                seam=int(a['seam'].sum()),seamLost=int(delta[:,a['seam']].sum()),samples=samples)


if __name__=='__main__':
    fixtures()
    p=Planet()
    print(json.dumps([measure(p,Path(sys.argv[1]),Path(sys.argv[2]),int(k)) for k in sys.argv[3:]],indent=1))
