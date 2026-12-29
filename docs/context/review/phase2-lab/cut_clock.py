"""All coincident connectivity changes, including routes that bypass a seasonal closure."""
from pathlib import Path
import ctypes as ct
from tempfile import TemporaryDirectory
from functools import lru_cache
import subprocess
from types import SimpleNamespace
from collections import Counter
import sys,json
import numpy as np
from scipy.sparse import csr_matrix
from scipy.sparse.csgraph import connected_components
from axis_routes import E,read,previous,setup,load,Planet,PRIMARY,put,require,clock
from route_state import content,unpack
from simulation import save
from sills import faces
from search4 import severed
from strategy import REACH,STEP

VERSION='lab-sill-clock-1'


@lru_cache(None)
def kernel():
    with TemporaryDirectory() as folder:
        lib=Path(folder)/'clock.so'
        subprocess.run(['c++','-std=c++17','-Wall','-Wextra','-Werror','-fPIC','-O3','-shared',
                       str(Path(__file__).with_suffix('.cpp')),'-o',str(lib)],check=True)
        call=ct.CDLL(str(lib)).cut_clock
    i,b=[np.ctypeslib.ndpointer(np.dtype(k),flags=('C_CONTIGUOUS','ALIGNED')) for k in ('i4','u1')]
    call.argtypes=[ct.c_int]*4+[i,b,b,i,i,i,b]
    call.restype=ct.c_int
    return call


def measure(adj,wet,times,links,blocks):
    n=len(wet)
    def valid(a,shape):
        if (not isinstance(a,np.ndarray) or a.dtype.kind not in 'iu' or a.shape!=shape or
                np.any((a<0)|(a>=n))):
            raise ValueError('invalid cells')
        return np.ascontiguousarray(a,np.int32)
    if (not n or wet.shape!=(n,) or wet.dtype!=bool or times.ndim!=2 or times.shape[1]!=n
            or times.dtype!=bool or not len(times) or not len(links)
            or n>=2**29 or len(links)*(1+len(blocks))>=2**31):
        raise ValueError('dimensions')
    a=valid(adj,(n,4))
    q=valid(links,(len(links),6))
    if not np.all((a[a]==np.arange(n)[:,None,None]).any(2)):
        raise ValueError('one-way edge')
    first=np.array([0,0]+[len(z) for z in blocks],np.int64).cumsum()
    if first[-1]>=2**31 or np.any(np.diff(first[1:])<=0):
        raise ValueError('cut size')
    cells=valid(np.asarray([c for z in blocks for c in z]) if len(blocks) else np.empty(0,np.int32),(first[-1],))
    v=np.empty((len(times),len(blocks)+1,len(q)),np.uint8)
    problem=kernel()(n,len(times),len(q),len(blocks)+1,a,np.ascontiguousarray(wet,np.uint8),
             np.ascontiguousarray(times,np.uint8),q,first.astype(np.int32),cells,v)
    if problem:
        raise ValueError('bad crossing',problem)
    if (np.any((v&7)&~v[:,:1]) or np.any(((v&2)!=0)&((v&5)!=5)) or np.any(((v&8)!=0)&((v&6)!=0))):
        raise ValueError('spurious gain')
    return v


def independent(adj,wet,active,links,block):
    n=len(wet)
    live=active.copy()
    live[list(block)]=False
    a,b=links.T[:2]
    i,d=np.nonzero(live[:,None]&live[adj])
    j=adj[i,d]
    def sets(k,h):
        return connected_components(csr_matrix((np.ones(len(k),bool),(k,h)),shape=(n,n)),directed=False)[1]
    joint=sets(i,j)
    same=wet[i]==wet[j]
    apart=sets(i[same],j[same])
    u,x,y,w=links.T[2:]
    all_=np.all(live[links],axis=1)
    v=live[a]&live[b]&(joint[a]==joint[b])
    water=live[x]&live[y]&(apart[x]==apart[y])
    fixed=all_&water&(apart[a]==apart[u])&(apart[w]==apart[b])
    gone=np.isin(x,block)|np.isin(y,block)
    return sum(b.astype(np.uint8)<<k for k,b in enumerate((v,fixed,water,gone)))


def proposals(s):
    # Include temporarily dry banks. Check simultaneous existence separately.
    t=s.t
    base=SimpleNamespace(clear=s.calendar.any(0)&~t.liquid,liquid=t.liquid,body=t.body,sea=t.sea)
    rows=faces(s.p,base)
    cuts=severed(s.p.neighbors,t.liquid,[a['block'] for a in rows])
    main={k['anchorCell'] for k in s.kin['continents']}
    geo={}
    for r in s.packet['groups']:
        for k in r['members']:
            pair=(r['sea'],k)
            assert k not in main and pair not in geo
            geo[pair]=r['id']
    for i,(row,cut) in enumerate(zip(rows,cuts,strict=True)):
        a,b=row['bodies']
        marine=row['sea']
        islands={u for u in (a,b) if u not in main}
        g={geo.get((marine,u)) for u in islands}
        group=next(iter(g)) if len(g)==1 and None not in g else None
        kind=('coastal_inlet' if not islands else None) if a==b else (
              'narrow_strait' if not islands else 'island_chain_lock' if group else None)
        simultaneous=s.calendar[:,row['banks']+row['block']].all(1)
        assert 0<row['km']<row['span']<=REACH and np.all(t.sea[row['block']]==marine)
        row.update(cut=bool(cut),type=kind,group=group,open=int(simultaneous.sum()),
             id='survey_'+str(marine)+'_'+'_'.join(map(str,row['banks'])))
    assert len({r['id'] for r in rows})==len(rows)
    return rows


def requests(st,routes):
    t=st.s.t
    pairs=[]
    for v in routes:
        if len(v['legs'])!=1:
            raise ValueError('requires separate fixed-terminal measurements per leg')
        l,r=v['landfall']
        i,j=v['pair']
        pairs.append(t.parent[[st.ends[i],st.ends[j],t.bank[l],t.water[l],t.water[r],t.bank[r]]])
    return np.asarray(pairs)


def scan(st):
    s=st.s
    routes,receipt=previous(st)
    r=routes['routes']
    t=s.t
    links=requests(st,r)
    survey=proposals(s)
    blocks=[x['block'] for x in survey]
    wet=t.liquid
    _,times,index,cnt=np.unique(np.packbits(s.calendar,axis=1),return_index=True,return_inverse=True,
                                return_counts=True,axis=0)
    index=index.ravel()
    masks=s.calendar[times]
    series=measure(s.p.neighbors,wet,masks,links,blocks)
    assert np.array_equal(s.calendar,masks[index])
    table=series.transpose(1,2,0)
    initial=table[0]
    verified=0
    # Verify all masks for no cut against independently recovered transport receipts.
    for j,x in enumerate(r):
        assert clock(initial[j,index]&1>0,s.n)==x['reachable']
        left=np.zeros(len(index),bool)
        for a,b in x['window']['windows']:
            left[a:b]=True
        assert not np.any(left&(initial[j,index]&2==0))
    # Independent removals before, between and after tree splits.
    for j in sorted(set([0,len(blocks),len(blocks)//2,1,*[i+1 for i,r in enumerate(survey) if r['cut']][:2]])):
        for k in {0,len(masks)-1,len(masks)//2,int(masks.sum(1).argmin())}:
            ref=independent(s.p.neighbors,wet,masks[k],links,blocks[j-1] if j else [])
            assert np.array_equal(table[j,:,k],ref)
            verified+=1
    footprints=[]
    for x in r:
        path=t.address(x['tokens'])
        footprints.append(set(t.parent[path].tolist()))
    totals=Counter()
    for j,row in enumerate(survey):
        hits=[k for k,f in enumerate(footprints) if not f.isdisjoint(row['block'])]
        row['hit']=hits
        after=table[j+1]
        killed=(after[:,0]&8)>0
        assert np.all(((after&8)>0)==killed[:,None])
        row['removed']=np.flatnonzero(killed).tolist()
        assert set(row['removed'])<=set(hits)
        totals['hit']+=int(bool(hits))
        totals['observations']+=len(hits)
        totals['cut']+=int(row['cut'])
        totals['cutAndHit']+=int(bool(hits) and row['cut'])
        totals['noTerminals']+=int(bool(hits) and not row['removed'])
        for bit,key in ((1,'network'),(2,'berths'),(4,'water')):
            old=initial&bit>0
            now=after&bit>0
            days=(old&~now)@cnt
            gone=np.flatnonzero(days>0)
            row[key]=[[int(k),int(days[k])] for k in gone]
            totals[key+'Changed']+=len(gone)
            totals[key+'Gone']+=int((~now.any(1)&old.any(1)).sum())
            totals[key+'Background']+=len(set(gone)-set(hits))
            totals[key+'SurvivePorts']+=int((days[~killed]>0).sum())
    totals.update(tests=len(survey),lines=len(r),checks=verified,queries=len(survey)*len(r)*len(index),
                  groups=sum(r['type']=='island_chain_lock' for r in survey))
    pack=dict(index=index,masks=times,counts=cnt,terminals=links)
    for bit,name in ((1,'network'),(2,'berths'),(4,'water')):
        pack[name]=np.packbits((table&bit)>0,axis=-1,bitorder='little')
    save(str(s.base/f'{s.s}-sill-clock.npz'),**pack)
    key=content(pack)
    assert key==content(unpack(s.base/f'{s.s}-sill-clock.npz'))
    tag=dict(seed=s.s,i=s.meta['i'],version=VERSION,route=receipt['sha'],physical=s.meta['origin'],
           support=s.meta['bank'],clock=s.meta['clock'],tides=key,step=STEP,limit=REACH)
    sha=put(s.base/f'{s.s}-sill-clock.json',dict(**tag,sections=survey))
    print(s.s,dict(totals),file=sys.stderr,flush=True)
    return dict(**tag,sha=sha,counts=dict(totals),types=dict(Counter(str(k['type']) for k in survey)))


if __name__=='__main__':
    out=Path(sys.argv[1])
    p=Planet()
    ids=list(map(int,sys.argv[2:])) or PRIMARY
    print(json.dumps([scan(setup(load(out,p,k))) for k in ids],allow_nan=False,indent=1))
