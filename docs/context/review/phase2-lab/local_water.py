"""Physical links between actual island pairs, with wet alternatives outside sampled terminals."""
from pathlib import Path
from hashlib import sha256
import sys
import json
from itertools import combinations
import numpy as np
from scipy.sparse.csgraph import connected_components
from scipy.sparse import csr_matrix
from approach_verify import row
from roots import read,fingerprint
from water_support import read_geometry
from shore_join import verify_ports
from marine_links import parent,grouped,require
from ledger5 import content
from sphere import Planet,N
from simulation import emit,digest
from proof4 import unpack
from links5 import windows


def component_book(p,packed,target):
    # Connected fibres and all cross-parent edges are certified by open_water.physical.
    if not (packed.ndim==2 and packed.dtype==np.uint8 and packed.shape[1]==N//8 and
            np.all(target>=0) and np.all(target<N)):
        raise ValueError('bad water support')
    seen={}
    masks=[]
    when=[]
    for v in packed:
        key=v.tobytes()
        if key not in seen:
            opened=np.unpackbits(v,bitorder='little').astype(bool)
            valid=opened[p.i]&opened[p.j]
            a,b=p.i[valid],p.j[valid]
            g=csr_matrix((np.ones(len(a),bool),(a,b)),shape=(N,N))
            _,labels=connected_components(g,directed=False)
            ids=np.where(opened[target],labels[target],-1)
            seen[key]=len(masks)
            masks.append(ids)
        when.append(seen[key])
    return np.stack(masks)[when].T.copy(),len(masks)


def coded(grid,occupancy):
    if (grid.shape!=occupancy.shape or occupancy.dtype!=bool or
            (occupancy&(grid<0)).any() or np.any(grid>=N)):
        raise ValueError('landing outside open sea')
    _,tick=np.where(occupancy)
    return np.unique(N*tick+grid[occupancy])


def common(a,b,n):
    t=np.intersect1d(a,b,assume_unique=True)//N
    return np.bincount(t,minlength=n)>0


def pairwise(grid,signal,term):
    n=grid.shape[1]
    require(signal.shape==grid.shape and not np.any(((signal&32)!=0)&((signal&1)==0)),'closed port')
    contacts={}
    for key,rows in term.items():
        contacts[key]=tuple(coded(grid[rows],signal[rows]&bit!=0) for bit in (1,32))
    def pair(h,a,b):
        if a==b:
            raise ValueError('same island')
        open_window,anchored=[common(left,right,n) for left,right in
                              zip(contacts[h,a],contacts[h,b],strict=True)]
        require(not (anchored&~open_window).any(),'unsupported dry origin')
        return open_window,anchored
    return pair


def availability(ports,table,wet,path,g,bank,grid,signals,sea):
    p=path['path']
    h=path['sea']
    if (len(p)<3 or len(set(p))!=len(p) or (p[0],p[1]) not in ports or
            (p[-1],p[-2]) not in ports or h!=g['sea']):
        raise ValueError('wrong endpoint')
    ids=[ports[p[0],p[1]],ports[p[-1],p[-2]]]
    areas=bank['area'][ids].tolist()
    require(areas==[path['a'],path['b']] and len(set(areas))==2 and set(areas)<=set(g['members']) and
            np.all(bank['sea'][ids]==h),'misattributed island')
    first,last=table[ids]
    index=parent(np.array(p[1:-1],dtype=np.int64))
    require((index>=0).all() and (index<N).all() and np.all(sea[index]==h),'inland step')
    ends=((signals[first]&signals[last])&1)!=0
    reach=ends&(grid[first]==grid[last])
    direct=ends&np.logical_and.reduce(wet[np.unique(index)],axis=0)
    anchor=direct&((signals[first]&signals[last]&32)!=0)
    require(not (direct&~reach).any(),'unsupported bridge')
    return ids,ends,reach,direct,anchor


def geometry(p,wet,book,bank,mesh,rank,groups,arrivals):
    # Complete sea components at the two real contacts of every landing.
    contacts=book['contacts']
    inverse=book['link']
    profile=book['signals']
    endpoints=contacts[:,1]
    n=len(wet)
    wetCells=np.unpackbits(wet,axis=1,bitorder='little').astype(bool).T.copy()
    grid,states=component_book(p,wet,endpoints)
    require(np.array_equal(grid>=0,wetCells[endpoints]),'wet labels')
    assigned=grouped(groups['groups'])
    lookup={}
    for k,r in enumerate(contacts):
        a,b,_,body=r[:4]
        h=mesh['sea'][b]
        require(mesh['body'][a]==body and h>=0,'wrong parent')
        if (h,body) in assigned:
            lookup.setdefault((h,body),[]).append(k)
    require(set(lookup)==set(assigned),'unrepresented member')
    accessibility=pairwise(grid,profile,lookup)
    ports={tuple(x):j for j,x in enumerate(bank['pairs'])}
    require(len(ports)==len(bank['pairs'])==len(inverse),'duplicate berth')
    require(np.array_equal(contacts[inverse,:2],parent(bank['pairs'])),'collapsed landing')
    groups_by_id={v['id']:v for v in groups['groups']}
    edges={(v['sea'],v['a'],v['b']):v for v in rank['rows']}
    support={}
    tested=0
    for v in groups['links']:
        if not v['common']:
            continue
        h,a,b=v['sea'],v['a'],v['b']
        key=(h,min(a,b),max(a,b))
        group=groups_by_id[assigned[h,a]]
        require(assigned[h,a]==assigned[h,b],'group mismatch')
        path=edges[h,a,b]
        require(v['km']==path['km'],'changed length')
        def check(data):
            return availability(ports,inverse,wetCells,data,group,bank,grid,profile,mesh['sea'])
        ix,ends,reach,direct,anchor=check(path)
        reverse={**path,'a':b,'b':a,'path':path['path'][::-1]}
        rev=check(reverse)
        assert ix==rev[0][::-1] and all(np.array_equal(x,y) for x,y in
               zip(rev[1:],(ends,reach,direct,anchor),strict=True))
        if not tested:
            for bad in [{**path,'b':a},{**path,'sea':-1},{**path,'path':[-1]+path['path'][1:]},
                        {**path,'path':path['path'][:2]+path['path']},
                        {**path,'path':path['path'][:2]+[int(bank['pairs'][ix[0],0])]+path['path'][2:]}]:
                try:
                    check(bad)
                except ValueError:
                    tested+=1
                else:
                    raise AssertionError('bad route accepted')
        item=dict(a=a,b=b,km=path['km'],ports=ix,trace=digest(np.array(path['path'])),
                  ends=windows(ends),samePort=windows(reach),line=windows(direct),coreLine=windows(anchor))
        trace=tuple(path["path"])
        support.setdefault(key,[]).append((item,direct,anchor,min(trace,trace[::-1])))
    matrix=[]
    for g in groups['groups']:
        h=g['sea']
        records=[]
        for a,b in combinations(sorted(g['members']),2):
            available,rooted=accessibility(h,a,b)
            geo=support.get((h,a,b),[])
            traces={}
            direct_union=np.zeros(n,bool)
            ports_union=np.zeros(n,bool)
            for item,direct,anchor,trace in geo:
                assert not (direct&~available).any() and not (anchor&~rooted).any()
                require(item['samePort']['count']<=int(available.sum()),'missing sea service')
                traces.setdefault(trace,item)
                direct_union|=direct
                for beg,end in item['samePort']['intervals']:
                    ports_union[beg:end]=True
            assert not (direct_union&~ports_union).any() and not (ports_union&~available).any()
            records.append(dict(a=a,b=b,paths=list(traces.values()),sameSea=windows(available),
                                core=windows(rooted),directUnion=windows(direct_union),samePortUnion=windows(ports_union),
                                bySeason=available.reshape(4,-1).sum(1).tolist(),
                                coreBySeason=rooted.reshape(4,-1).sum(1).tolist()))
        sampled=sorted(r['route'] for r in arrivals if r['through'] and g['id'] in r['local'])
        matrix.append(dict(archipelagoId=g['id'],members=g['members'],sea=h,macro=sampled,pairs=records))
    require(tested==5,'missing rejection observations')
    return matrix,states,tested


def analyze(p,q,out,s):
    from roots import CONFIRMED
    cert=CONFIRMED[s]
    proof=read(out/f'{s}-motion.json')
    motion=unpack(out/f'{s}-motion.npz')
    require(fingerprint(proof)==row('motion',s)['receipt'] and content(motion)==proof['fields'],'surface')
    groups=read(out/f'{s}-local.json')
    rank=read(out/f'{s}-shore.json')
    book=unpack(out/f'{s}-access.npz')
    data=read(out/f'{s}-access.json')
    entries=read(out/f'{s}-contacts.json')
    arrivals=read(out/f'{s}-destinations.json')
    for v,k,t in [(rank,'shore','shore'),(entries,'shore','records'),(groups,'locality','result'),
                  (arrivals,'destinations','record'),(data,'approach','record')]:
        require(v['origin']==cert['origin'] and fingerprint(v)==row(k,s)[t],k)
    require(content(book)==data['trace'] and proof['clock']==cert['ledger']==data['ledger'],'ledger')
    bank=unpack(q/'network'/'cosine-1'/f'{s}-ports.npz')
    verify_ports(entries['coastContacts'],bank)
    _,mesh=read_geometry(q,s)
    assert np.array_equal(mesh['sea'],motion['sea'])
    matrix,n,negative=geometry(p,motion['window'],book,bank,mesh,rank,groups,arrivals['expanded'])
    result=dict(version='local-marine-links-1',seed=s,physical=cert['origin'],clock=cert['ledger'],
                coverage=proof['address'],dt=proof['dt'],steps=data['steps'],groups=matrix)
    dest=out/f'{s}-marine-pairs.json'
    emit(dest,result)
    pairs=[e for g in matrix for e in g['pairs']]
    lines=[x for r in pairs for x in r['paths']]
    return dict(seed=s,origin=cert['origin'],sha=sha256(dest.read_bytes()).hexdigest(),
        groups=len(matrix),negative=negative,waterStates=n,pairs=len(pairs),direct=len(lines),
        noMacro=sum(not g['macro'] for g in matrix),
        localOnly=sum(not g['macro'] and any(e['sameSea']['count'] for e in g['pairs']) for g in matrix),
        always=sum(e['sameSea']['count']==data['steps'] for e in pairs),
        ever=sum(e['sameSea']['count']>0 for e in pairs),
        cores=sum(e['core']['count']>0 for e in pairs),
        dryGap=sum(e['sameSea']['count']-e['core']['count'] for e in pairs),
        lineSteps=sum(e['line']['count'] for e in lines),
        bypass=sum(e['samePort']['count']-e['line']['count'] for e in lines),
        blocked=sum(e['ends']['count']-e['samePort']['count'] for e in lines),
        additional=sum(e['sameSea']['count']-e['samePortUnion']['count']
                       for e in pairs if e['paths']))


def fixture():
    # Both shores open. The central corridor closes. One further landing remains reachable.
    grid=np.array([[0,0,1,-1],[0,2,1,1],[0,0,-1,1]])
    flag=(grid>=0).astype(np.uint8)
    flag[0,:2]|=32
    flag[1,0]|=32
    keys={(13,4):[0,2],(13,5):[1]}
    now,core=pairwise(grid,flag,keys)(13,4,5)
    assert now.tolist()==[True,False,True,True] and core.tolist()==[True,False,False,False]
    flag[0,3]=1
    try:
        pairwise(grid,flag,keys)
    except ValueError:
        return
    raise AssertionError('missing evidence accepted')


if __name__=='__main__':
    fixture()
    p=Planet()
    print(json.dumps([analyze(p,Path(sys.argv[1]),Path(sys.argv[2]),int(k)) for k in sys.argv[3:]],indent=1))
