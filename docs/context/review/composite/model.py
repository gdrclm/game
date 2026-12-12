"""Constrained end members on frozen sources. Distances are in meridional steps."""
from collections import Counter
import json
import numpy as np
import shapely as sh
from shapely.affinity import affine_transform
from scipy.sparse import coo_matrix
from survey import b, S, VERSION

PAIR=np.column_stack([b.T,b.M])


def read(folder):
    table=json.loads((folder/'survey.json').read_text())
    if table['version']!=VERSION or table['ratio']!=S:
        raise ValueError('Unrecognized source or scale')
    return json.loads((folder/'templates.json').read_text()),np.array(table['sedimentByGroup'])


def assemble(src,base,templates):
    """Match the same bodies before alternate clipping. The original seed owns the orientation."""
    shapes=[]
    claims=[]
    cells={}
    for old in sorted(src,key=lambda x:(x.priority,x.key),reverse=True):
        t=templates[str(old.sample)]
        seed=int(old.key.split('/')[1],16)
        rng=b.random_stream(seed,['mark',int(old.key.split('/')[-1])])
        assert b.OBS['donors'][rng.integers(len(b.OBS['donors']))]['id']==old.sample
        assert int(rng.bit_generator.random_raw())==old.priority
        angle=rng.uniform(0,2*np.pi)-t['angle']
        c,s=np.cos(angle),np.sin(angle)
        cen=old.geometry.centroid
        def box(bounds):
            return affine_transform(sh.box(*bounds),[c,-s,s,c,cen.x,cen.y])
        polys=[box(bounds) for bounds in t['boxes']]
        shell=sh.union_all(polys)
        assert shell.is_valid and shell.geom_type=='Polygon' and abs(shell.area-old.geometry.area)<1e-8
        parts=[]
        for i,k,p in zip(t['source'],t['profile'],polys,strict=True):
            cells[old.key,i]=p
            parts.append(b.Piece(old.key,p,((k,1.),)))
        shapes.append(b.Body(old.key,old.priority,old.sample,shell,tuple(parts)))
        for i,face,bounds in sorted(t['regions']):
            claims.append((old.key,i,face,box(bounds)))
    core=b.owned(shapes,base)
    return shapes,core,cells,claims


def allocate(shapes,core,cells,claims):
    # Reserve full corridors only. Touching a source at a common edge costs no area.
    reasons=Counter()
    assigned=[]
    used=set()
    shells=[s.geometry for s in shapes]
    cores=sh.union_all(shells)
    pieces=[p for p in core if not p.source.endswith('/A1')]
    substrate=[p for p in core if p.source.endswith('/A1')]
    polygons=[p.polygon for p in pieces]
    tree=sh.STRtree(polygons)
    for key,i,face,patch in claims:
        donor=cells[key,i]
        if not b.FRAME.covers(patch) or not b.FRAME.covers(donor):
            reasons['clipped']+=1
            continue
        if (key,i) in used:
            reasons['reused']+=1
            continue
        matches=[int(j) for j in tree.query(donor) if pieces[j].source==key
                 and polygons[j].symmetric_difference(donor).area<1e-10]
        if not matches:
            reasons['obscured']+=1
            continue
        if patch.intersection(cores).area>1e-10:
            reasons['overCore']+=1
            continue
        if any(patch.intersection(a['poly']).area>1e-10 for a in assigned):
            reasons['competing']+=1
            continue
        assert len(matches)==1 and patch.distance(donor)<1e-10
        used.add((key,i))
        assigned.append(dict(source=key,cell=i,face=face,idx=matches[0],poly=patch,tiles=[]))
    # A single partition supports all interventions, even the zero action.
    tree=sh.STRtree([a['poly'] for a in assigned])
    for p in substrate:
        rest=p.polygon
        for j in sorted(tree.query(rest)):
            a=assigned[j]
            part=rest.intersection(a['poly'])
            if part.area>1e-13:
                a['tiles'].append(len(pieces))
                pieces.append(b.Piece(p.source,part,p.profiles))
                rest=rest.difference(a['poly'])
        # Index disconnected residuals separately. A common bounding box
        # can span an entire cell in the gap between two remnants.
        for fragment in sh.get_parts(rest):
            if fragment.area>0:
                pieces.append(b.Piece(p.source,fragment,p.profiles))
    b.validate(pieces,b.FRAME)
    for a in assigned:
        assert abs(sum(pieces[k].polygon.area for k in a['tiles'])-a['poly'].area)<1e-9
    assert sum(reasons.values())+len(assigned)==len(claims)
    return pieces,assigned,dict(reasons)


def values(pieces):
    return PAIR[[p.profiles[0][0] for p in pieces]].copy()


def operate(pieces,claims,sediment,mode,raw=None):
    if mode not in ('','X','S','XS','SX'):
        raise ValueError('Invalid or repeated action')
    before=values(pieces)
    if raw is not None:
        for path in claims:
            before[path['idx']]=raw[path['cell']][:2]
    after=before.copy()
    area=sh.area([p.polygon for p in pieces])
    ledger=[]
    seen=set()
    debit=np.zeros(2)
    for r in claims:
        j=r['idx']
        dest=r['tiles']
        if not dest or len(set(dest+[j]))!=len(dest)+1 or seen.intersection(dest+[j]):
            raise ValueError('Repeated or missing allocation')
        seen.update(dest+[j])
        if pieces[j].source!=r['source'] or any(not pieces[k].source.endswith('/A1') for k in dest):
            raise ValueError('Broken material lineage')
        a=area[j]
        b1=area[dest].sum()
        sed=sediment[pieces[j].profiles[0][0]] if raw is None else raw[r['cell']][2:]
        rock=before[j]-sed
        if not (a>0 and b1>0 and np.all(sed>=0) and np.all(rock>0)):
            raise ValueError('Bad stock')
        lam=(a+b1)/a
        expelled=area[dest]@before[dest] if 'X' in mode else np.zeros(2)
        debit+=expelled
        # These are disjoint layers. Compute both from the original reservoirs.
        for action in mode:
            if action=='X':
                after[j]+=rock/lam-rock
                after[dest]+=rock/lam-before[dest]
            else:
                after[j]-=sed
                after[dest]+=sed*a/b1
        ids=[j]+dest
        err=area[ids]@(after[ids]-before[ids])+expelled
        assert np.max(abs(err))<1e-8
        ledger.append(dict(source=r['source'],cell=r['cell'],face=r['face'],background=pieces[dest[0]].source,
                           a=a,b=b1,dilation=lam,exportA1=expelled.tolist(),availableSed=(a*sed).tolist(),
                           availableRock=(a*rock).tolist(),receiver=(area[dest]@after[dest]/b1).tolist(),
                           donor=after[j].tolist(),error=err.tolist()))
    if not (np.isfinite(after).all() and (after[:,0]>0).all() and
            ((after[:,1]/after[:,0])>1.02).all() and ((after[:,1]/after[:,0])<3.34).all()):
        raise ValueError('Invalid density or thickness')
    err=(area@after+debit)/(area@before)-1
    assert max(abs(err))<1e-11
    return after,dict(stock=(area@after).tolist(),exportA1=debit.tolist(),relative=err.tolist()),ledger


def projection(pieces,shape):
    # Reuse the exact area witnesses. Profile IDs refer to the unmodified inventory.
    g=b.project(pieces,*shape)
    c,i,x=np.array(g['witnesses']).T
    weights=coo_matrix((x,(c.astype(int),i.astype(int))),shape=(len(g['T']),len(pieces))).tocsr()
    assert np.max(abs(weights@values(pieces)-np.c_[g['T'],g['mass']]))<1e-10
    w,h,step=shape
    box=sh.box(-w*step/2,-h*step/2,w*step/2,h*step/2)
    area=sh.area(sh.intersection([p.polygon for p in pieces],box))
    return g,weights,area


def apply(proj,columns):
    g,weights,area=proj
    result=weights@columns
    error=np.max(abs(result.sum(0)*g['step']**2/(area@columns)-1))
    assert error<1e-10
    return result,error
