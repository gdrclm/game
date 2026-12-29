"""Join the last downhill edge to the correct coast before aggregating flux or opportunities."""
from pathlib import Path
import json
import sys
import numpy as np
from environment_join import E,read,states,Planet,put,bind,content,fingerprint,sha256
from coast_clock import stored_clock,require
from ledger5 import NAMES
from pin import KM
from sphere import R
from simulation import save

VERSION='lab-coastal-mouth-1'


def reach(p,z,down,basins,ids):
    """Trace terminal banks in low-to-high order. Split shared receiving cells by incoming edge."""
    n=len(z)
    land=z>0
    dry=np.flatnonzero(land)
    if not (z.shape==down.shape==basins.shape==ids.shape==(n,) and down.dtype.kind in 'iu'
            and np.array_equal(ids>=0,land) and np.isfinite(z).all() and (down>=-1).all() and (down<n).all()):
        raise ValueError('invalid drainage source')
    src=dry[down[dry]>=0]
    dst=down[src]
    if not (np.all(z[src]>z[dst]) and np.all((p.neighbors[src]==dst[:,None]).any(1))):
        raise ValueError('unphysical tributary')
    bank=src[~land[dst]]
    exit_id=np.full(n,-1,np.int32)
    exit_id[bank]=bank
    mount=land[dst]
    u,v=src[mount],dst[mount]
    if np.any((ids[u]!=ids[v])|(basins[u]!=basins[v])) or not np.array_equal(down[bank],basins[bank]):
        raise ValueError('crossed watershed')
    edge=np.zeros(n)
    xyz=p.xyz
    edge[u]=2.*np.arcsin(np.linalg.norm(xyz[u]-xyz[v],axis=1)/2)*(R/1000)
    distance=np.zeros(n)
    for k in u[np.argsort(z[u],kind='stable')]:
        j=down[k]
        exit_id[k]=exit_id[j]
        distance[k]=edge[k]+distance[j]
    estuary=exit_id>=0
    if not (np.array_equal(estuary[dry],~land[basins[dry]]) and
            np.array_equal(down[exit_id[estuary]],basins[estuary])):
        raise ValueError('ambiguous drainage')
    counts=np.bincount(exit_id[estuary],minlength=n)
    furthest=np.full(n,-1,np.int32)
    rows=np.flatnonzero(estuary)
    order=rows[np.lexsort((rows,-distance[rows],exit_id[rows]))]
    targets,first=np.unique(exit_id[order],return_index=True)
    require(np.array_equal(targets,bank),'mouth coverage')
    furthest[targets]=order[first]
    indegree=np.bincount(v,minlength=n)
    heads=furthest[bank]
    require(np.all(indegree[heads]==0) and np.all(counts[bank]>0),'headwater')
    return bank,exit_id,counts,heads,distance


def joins(grid,packet,bank,dest,n):
    a=grid['contacts']
    pair=a[:,0]*n+a[:,1]
    require(len(np.unique(pair))==len(a),'repeated pair')
    ordered=np.argsort(pair)
    desired=bank*n+dest
    place=np.searchsorted(pair[ordered],desired)
    require(np.all(place<len(pair)) and np.array_equal(pair[ordered[place]],desired),'no physical mouth')
    owner=np.full(len(a),-1)
    for j,item in enumerate(packet['coastContacts']):
        indices=np.unique(grid['link'][item['rows']])
        reference=packet['entries'][j]
        require(reference['access']==item['sourceAccess'] and
                reference['coastalNodeId']==item['coastalNodeId'],'wrong access')
        token=reference['root']
        # The stable access ID, mixed grid token and macro core are distinct addresses.
        core=-1-token if token<0 else token//64
        require((owner[indices]<0).all() and np.all(a[indices,2]==core)
                and np.all(a[indices,3]==item['area']),'duplicate or misbound contact')
        owner[indices]=j
    require((owner>=0).all(),'gap in coastal ownership')
    return ordered[place],owner[ordered[place]]


def masks(ledger,bank,dest,signals,n):
    """Intervals only. An overlap is not a measurement of transferred mass during the overlap."""
    def take(name,ids):
        a=ledger['tick'][:,NAMES.index(name)]
        return ((a[:,ids//8]>>(ids%8).astype(np.uint8))&1).astype(bool).T
    dry=~take('flood',bank)
    wet=take('ocean',dest)
    require(np.array_equal(dry&wet,(signals&1)>0),'bank clock')
    flow=dry&take('flow',bank)
    new=dry&take('renewed',bank)
    require(not (new&~flow).any(),'renewal without flow')
    access=(signals&2)>0
    core=(signals&(1<<5))>0
    require(not ((access|core)&~(dry&wet)).any(),'access without landing')
    rows={}
    for name,value in [('warmFlow',flow),('newFlow',new),('open',dry&wet),('overlap',flow&wet),
                       ('newOpen',new&wet),('newAccess',new&access),('newCore',new&core),
                       ('wrongQuarter',new&np.roll(wet,n,axis=1))]:
        rows[name]=value.reshape(len(bank),4,n).sum(2)
    require(np.array_equal(rows['warmFlow']>0,ledger['warmDryOut'][:,bank].T>0)
            and np.array_equal(rows['newFlow']>0,ledger['warmDryRenewed'][:,bank].T>0),'local mass witness')
    return rows


def balance(rows,observed):
    idx={r['id']:r for r in observed if r['outlet']>=0}
    bins={}
    for r in rows:
        k=r['basin']
        require(k in idx and r['water']==idx[k]['outlet'],'outlet ownership')
        arr=bins.setdefault(k,np.zeros(4))
        arr+=np.array([r['area'],*map(lambda field:sum(r[field]),('kg','warmKg','renewalKg'))])
    expected={k for k in idx if idx[k]['kind']!='endorheic'}
    require(expected==set(bins),'coverage of external drainage')
    total=np.zeros(4)
    worst=0.
    for k,actual in bins.items():
        w=idx[k]
        ref=np.array([w['cells'],w['outletKg'],w['outletWarmKg'],w['renewalWarmKg']])
        require(actual[0]==ref[0] and np.allclose(actual,ref,rtol=3.e-12,atol=0.),'repeated or lost discharge')
        worst=max(worst,float(np.max(abs(actual-ref)/np.where(ref==0,1.,ref))))
        total+=actual
    return dict(basins=len(bins),area=int(total[0]),totalKg=float(total[1]),warmKg=float(total[2]),
                renewedKg=float(total[3]),relative=worst)


def records(p,m,x,obs,ledger,g,packet,coord,source):
    z=x['z']
    n=m['steps']
    down=x['down']
    ids=coord['drainage']
    bank,exit_id,cells,heads,distance=reach(p,z,down,x['basins'],ids)
    dest=down[bank]
    idx,coast=joins(g,packet,bank,dest,len(z))
    signals=g['signals'][idx]
    windows=masks(ledger,bank,dest,signals,n)
    discharge=obs['terminal'][8:,bank].T*p.area
    warm=ledger['warmDryOut'][:,bank].T*p.area
    fresh=ledger['warmDryRenewed'][:,bank].T*p.area
    require(np.all(fresh<=warm) and np.all(warm<=discharge*(1.+3.e-12)),'unavailable water')
    basin={r['riverBasinId']:r for r in source['groups']['riverBasins']}
    observed=[dict(**r,kind=basin[r['id']]['basinType']) for r in source['water']]
    rows=[]
    for j,k in enumerate(bank):
        owner=packet['coastContacts'][coast[j]]
        a='drain_'+str(ids[k])
        require(owner['seaRegionId']=='sea_'+str(coord['sea'][dest[j]]) and
                basin[a]['terminalSeaRegionIds']==[owner['seaRegionId']],'different sea')
        rows.append(dict(bank=int(k),water=int(dest[j]),contact=int(idx[j]),basin=a,sea=owner['seaRegionId'],
            coast=owner['coastalNodeId'],area=int(cells[k]),head=int(heads[j]),km=float(distance[heads[j]]),
            dropKm=float((z[heads[j]]-z[k])*KM),kg=discharge[j].tolist(),warmKg=warm[j].tolist(),
            renewalKg=fresh[j].tolist(),**{key:v[j].tolist() for key,v in windows.items()}))
    report=balance(rows,observed)
    unique,mult=np.unique(ids[bank],return_counts=True)
    assert len(unique)==report['basins']
    _,sibling=np.unique(dest,return_counts=True)
    history=windows['newFlow']
    exposed=windows['newOpen']
    both=windows['newAccess']
    report.update(mouths=len(bank),destinations=len(sibling),sharedSeaCell=int((sibling>1).sum()),
            sharedCatchment=int((mult>1).sum()),upstream=int((cells[bank]>1).sum()),
            sharedMax=int(mult.max()),destMax=int(sibling.max()),linked=len(np.unique(coast)),
            flux=int((discharge.sum(1)>0).sum()),current=int((warm.sum(1)>0).sum()),
            renewed=int((history.sum(1)>0).sum()),simultaneous=int((exposed.sum(1)>0).sum()),
            newCrossing=int((both.sum(1)>0).sum()),newCore=int((windows['newCore'].sum(1)>0).sum()),
            active=int(history.sum()),open=int(exposed.sum()),crossing=int(both.sum()),
            shifted=int(windows['wrongQuarter'].sum()),overstated=int((np.minimum(history,windows['open'])-exposed).sum()),
            shiftedCells=int(np.count_nonzero(exposed!=windows['wrongQuarter'])))
    arrays=dict(owner=exit_id,contact=idx,bank=bank,coast=coast,distance=distance)
    return rows,arrays,report,observed
def load(out,p,row,source,record):
    b,packet,g,_,coord=stored_clock(out,record,source)
    m,x,obs,_,ledger,_,_=bind(p,out,row)
    require(fingerprint(m)==record['origin']==packet['origin']==source['origin'] and
            content(ledger)==row['clock'] and m['seed']==source['seed'],'source')
    raw=(b/(str(m['seed'])+'-environment.json')).read_bytes()
    require(sha256(raw).hexdigest()==source['input'],'environment')
    return b,(m,x,obs,ledger,g,packet,coord,json.loads(raw))


def scan(out,p,row,source,record):
    b,context=load(out,p,row,source,record)
    rows,arrays,report,_=records(p,*context)
    s=row['seed']
    path=b/str(s)
    stamp=dict(mode=row['mode'],origin=row['origin'],seed=s,steps=row['steps'],clock=row['clock'],
               input=source['input'],coast=record['sha'],signature=content(arrays),version=VERSION)
    save(str(path)+'-mouth.npz',**arrays)
    seal=put(Path(str(path)+'-mouth.json'),dict(**stamp,mouths=rows))
    print(s,row['mode'],report,flush=True,file=sys.stderr)
    return dict(**stamp,sha=seal,**report)


def series(out,indices):
    p=Planet()
    cases=states()
    sources=read(E/'environments.json')
    shores=read(E/'environment-shores.json')
    return [scan(out,p,cases[j],sources[j],shores[j]) for j in indices]


if __name__=='__main__':
    print(json.dumps(series(Path(sys.argv[1]),[int(k) for k in sys.argv[2:]] or range(5)),indent=1,allow_nan=False))
