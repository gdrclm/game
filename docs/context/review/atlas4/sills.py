"""Spherical wet-support cuts; no inference of trade or settlement from a graph cut."""
import sys
import json
from pathlib import Path
from itertools import combinations
from collections import Counter
import numpy as np
from settings import HERE, ROOTS, HOLDOUT
from proof4 import read, Planet, load, fingerprint, reject
from simulation import save, emit
from tiles import surface, components, attest, LIMIT, N, arc
from search4 import severed, Navigator, check_length
from links import cuts
from strategy import REACH, STEP


def faces(p,t):
    """Axial lines exit the chart on the reciprocal continuation, including folds."""
    length=np.linalg.norm(p.xyz[p.neighbors]-p.xyz[:,None],axis=2)
    from sphere import R
    distance=2*np.arcsin(length/2)*R/1000
    starts,direction=np.nonzero(t.clear[:,None]&t.liquid[p.neighbors])
    byPath={}
    for bank,d in zip(starts,direction,strict=True):
        u=bank
        inside=[]
        span=0.
        while True:
            v=p.neighbors[u,d]
            step=distance[u,d]
            if not inside:
                first=step
            span+=step
            if span>REACH:
                break
            if not t.liquid[v]:
                if not t.clear[v] or bank>=v or not inside:
                    break
                a,b=t.body[[bank,v]]
                path=tuple(map(int,inside))
                alias=min(path,path[::-1])
                width=float(span-.5*(first+step))
                row=dict(block=list(path),banks=[int(bank),int(v)],bodies=[int(a),int(b)],
                         sea=int(t.sea[inside[0]]),km=width,span=float(span))
                if alias not in byPath or (width,row['banks'])<(byPath[alias]['km'],byPath[alias]['banks']):
                    byPath[alias]=row
                break
            if v in inside:
                break
            inside.append(v)
            if d>=2 and v//256==u//256:
                d^=1
            u=v
    return sorted(byPath.values(),key=lambda m:(m['km'],m['banks']))


def memberships(derived):
    records=[]
    for mode in ('A','B'):
        for row in derived[mode]:
            if mode=='A':
                justified=row['distinguished'] and not row['rigidAlsoWet']
            else:
                justified=row['localMerger'] and row['formerWater']
            records.append(dict(mode=mode,id=row['id'],anchors=row['anchors'],supported=bool(justified)))
    return records


def classify(s,row,ancestry):
    a,b=row['bodies']
    sizeable=lambda k:s.sizes[k]>=LIMIT
    if a==b:
        return ('coastal_inlet' if sizeable(a) else None),None
    if sizeable(a) and sizeable(b):
        return 'narrow_strait',None
    islands={k for k in (a,b) if not sizeable(k)}
    matching=[g['id'] for g in ancestry if g['supported'] and islands<=set(g['anchors'])]
    if not matching:
        return None,None
    return 'island_chain_lock',sorted(matching)[0]


def terminals(p,t):
    # All physical ports already inventoried. Diagnostic comparisons isolate
    # endpoint composition from access. No quota on island generation.
    ordered=np.lexsort((t.portToken[:,1],t.portToken[:,0],t.shoreSlope,-t.operable.sum(0)))
    one={}
    spread={}
    for k in ordered:
        body,sea=int(t.area[k]),int(t.oceanId[k])
        key=(sea,body)
        one.setdefault(key,int(k))
        chosen=spread.setdefault(key,[])
        if len(chosen)>=(3 if t.sizes[body]>=LIMIT else 1):
            continue
        if not chosen or np.all(arc(t.xyz[t.water[k]],t.xyz[t.water[chosen]])/1000>=REACH):
            chosen.append(int(k))
    return np.array(list(one.values()),int),np.array(sum(spread.values(),[]),int)


def separate(sets,ids):
    """Count only dry sources that cannot recover contact by using another port."""
    unique,left=np.unique(ids,return_inverse=True)
    _,right=np.unique(sets,return_inverse=True)
    if not len(unique):
        return 0
    index=np.zeros((len(unique),int(max(right))+1),bool)
    index[left,right]=True
    return int(np.triu(~(index@index.T),1).sum())


def lost(components):
    sizes=np.unique(components,return_counts=True)[1]
    return int((len(components)**2-sizes@sizes)//2)


def partition(p,t,block,sources):
    sea=int(t.sea[block[0]])
    assert sea>=0 and np.all(t.sea[list(block)]==sea)
    mask=t.sea==sea
    mask[list(block)]=False
    groups=components(mask,p.i,p.j)
    assert len(np.unique(groups[mask]))>=2
    src=t.parent[t.water]
    side=groups[src]
    good=side>=0
    picks={k:lost(side[ids][side[ids]>=0]) for k,ids in sources.items()}
    row=dict(sea=sea,block=list(block),removed=int(np.sum((t.oceanId==sea)&~good)),
             splitPairs=lost(side[good]),bodyPairs=separate(side[good],t.area[good]),
             dryPairs=separate(side[good],t.hinterland[good]),**picks)
    if row['splitPairs']:
        # A pair of surviving facing sites witnessing actual separation.
        i=np.flatnonzero(good)[0]
        j=np.flatnonzero(good&(side!=side[i]))[0]
        row.update(witness=[int(i),int(j)])
    return row


def verify_split(t,nav,row,control):
    a,b=t.water[row['witness']]
    before,path=nav.go(a,b,control=control)
    after,_=nav.go(a,b,row['block'],control=control)
    assert after is None and before>0 and np.any(np.isin(t.parent[path],row['block']))
    row.update(testKm=before,afterKm=after,terminals=t.tokens[[a,b]].tolist())


def inspect(p,t,ancestry):
    one,spread=terminals(p,t)
    sources=dict(one=one,spread=spread,large=spread[t.sizes[t.area[spread]]>=7])
    wet=np.flatnonzero(t.liquid)
    observed=wet[severed(p.neighbors,t.liquid,[[int(q)] for q in wet])].tolist()
    reference=sorted(c for sea in np.flatnonzero(t.seas) for c in cuts(p.neighbors,t.sea==sea))
    assert observed==reference
    singles=[partition(p,t,[c],sources) for c in observed]
    nav=Navigator(t,t.seaNet)
    seen=set()
    for rec in singles:
        if rec['splitPairs']:
            verify_split(t,nav,rec,rec['sea'] not in seen and rec['sea']==t.ocean)
            seen.add(rec['sea'])
    records=faces(p,t)
    spans=[v['block'] for v in records]
    status=severed(p.neighbors,t.liquid,spans)
    distinct=[]
    witness=set()
    for m,flag in zip(records,status,strict=True):
        m['cut']=bool(flag)
        m['type'],m['family']=classify(t,m,ancestry)
        m['multiOnly']=len(m['block'])>1 and not set(m['block']).intersection(reference)
        if not m['cut']:
            continue
        if len(m['block'])==1:
            assert m['block'][0] in observed
        row=partition(p,t,m['block'],sources)
        if row['splitPairs'] and m['multiOnly']:
            # Different ways to cut the same arm are not multiple choke scores.
            key=(m['sea'],tuple(sorted(m['bodies'])))
            if key not in witness:
                verify_split(t,nav,row,len(witness)==0)
                witness.add(key)
            distinct.append(row)
        m['partition']=row
    def describe(rows):
        ocean=[r for r in rows if r['sea']==t.ocean]
        return dict(total=len(rows),mainSea=len(ocean),secondary=len(rows)-len(ocean),
                    **{k:sum(r[k]>0 for r in rows) for k in
                       ('splitPairs','bodyPairs','dryPairs','one','spread','large')})
    summary=dict(allWetCells=len(wet),articulation=describe(singles),portCuts=singles,
                 components=int(np.count_nonzero(t.seas)),transects=len(records),
                 kinds=dict(Counter(m['type'] or 'unresolved' for m in records)),
                 multiCell=sum(len(k)>1 for k in spans),allCuts=int(status.sum()),
                 multiPortNoSingle=describe(distinct),probes=nav.calls,
                 allPortContacts=len(t.bank),one=len(one),spread=len(spread),
                 linksToAncestry=[dict(**v,available=[int(np.sum(t.area==a)) for a in v['anchors']],
                    sharedSeas=sorted(set.intersection(*[set(map(int,t.oceanId[t.area==a])) for a in v['anchors']])),
                    sampled=sum(m['family']==v['id'] for m in records)) for v in ancestry])
    return summary,records,one,spread


def controls(p,t):
    reject(severed,p.neighbors,t.liquid,[[int(np.flatnonzero(t.clear)[0])]])
    reject(severed,p.neighbors,t.liquid,[[t.ocean,t.ocean]])
    reject(severed,p.neighbors,t.liquid,[[t.ocean,int(np.flatnonzero(t.marine)[-1])]])
    assert np.array_equal(t.address(t.tokens),np.arange(len(t.parent)))
    reject(t.address,np.array([64*N]))
    reject(t.address,np.array([-1-t.parent[t.bank[0]]]))
    reject(attest,p,t,t.bank[:1],t.water[:1],t.wet)
    reject(attest,p,t,t.water[[0,0]],t.bank[[0,0]],t.wet)
    bad=t.wet.copy()
    bad[t.parent[t.bank[0]]]=1
    reject(attest,p,t,t.water[:1],t.bank[:1],bad)
    shore=np.flatnonzero(t.oceanId==t.ocean)
    a=t.water[shore[0]]
    false=t.bank[shore[-1]]
    reject(attest,p,t,np.array([a]),np.array([false]),t.wet)
    nav=Navigator(t,t.seaNet)
    blocked=[int(t.parent[a])]
    reject(nav.go,a,a,blocked)
    reject(check_length,t,t.seaNet,np.array([a,false]),0.,np.zeros(N,bool))
    closed=np.flatnonzero(t.oceanId!=t.ocean)
    if len(closed):
        assert nav.go(a,t.water[closed[0]])[0] is None
    # Fixed physical graph fixtures. No port rows injected into generated maps.
    sea=np.zeros(N,bool)
    seq=np.arange(10020,10028)
    sea[seq]=True
    assert severed(p.neighbors,sea,[[seq[3]],[seq[6]]]).all()
    sea[seq+256]=True
    assert not severed(p.neighbors,sea,[[seq[3]]])[0]
    assert severed(p.neighbors,sea,[[seq[3],seq[3]+256]])[0]
    assert separate([1,1,2,2],[1,2,2,3])==1
    assert separate([1,1,2,2],[1,2,2,1])==0
    return dict(invalid=11,foreignSea=bool(len(closed)),detour=True,multi=True,dryAlternative=True)


def previous(seed):
    if seed not in ROOTS:
        return None
    result=read(HERE.parent/'atlas3/evidence'/f'{seed}-links.json')
    old=result['atlas2']['independent']
    assert all(v['afterKm'] is None and v['allPairs']>0 and v['lengthKm']>0 for v in old['portCuts'])
    if seed in ROOTS[2:]:
        assert len(old['portCuts'])==dict(zip(ROOTS[2:],(4,2)))[seed] and old['selectedCuts']==0
    return dict(atlas2=dict(all=[r['cell'] for r in old['portCuts']],limited=old['selectedCuts']),
                atlas3=dict(all=[r['cell'] for r in result['independent']['portCuts']],
                            limited=result['independent']['selectedCuts']))


def run(p,y,seed,folder='joint'):
    base=y/folder
    proof=read(base/f'{seed}-proof.json')
    m,x,o=load(p,y,seed,folder,pinned=proof['identity'])
    t=surface(p,x,o)
    cover=t.coverage(p,o)
    test=controls(p,t)
    support=read(base/f'{seed}-identity.json')
    assert support['z']==m['support'] and support['source']==m['geology']['source'] and support['seed']==seed
    relation=memberships(support)
    result,records,one,spread=inspect(p,t,relation)
    result.update(seed=seed,identity=proof['identity'],previous=previous(seed),coverage=cover,
                  controls=test,sections=fingerprint(records),certificate=fingerprint(support))
    emit(base/f'{seed}-cuts.json',result)
    emit(base/f'{seed}-sections.json',records)
    save(base/f'{seed}-ports.npz',pairs=t.portToken,wet=t.operable,area=t.area,
                        sea=t.oceanId,access=t.hinterland,km=t.coastDistance,slope=t.shoreSlope,
                        single=one,distributed=spread)
    print(seed,cover['landfalls'],result['articulation'],result['transects'],
          result['multiPortNoSingle'],flush=True)


if __name__=='__main__':
    p=Planet()
    y=Path(sys.argv[1])
    for key in sys.argv[2:]:
        run(p,y,int(key))
