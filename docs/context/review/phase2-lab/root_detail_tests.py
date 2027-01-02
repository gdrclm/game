"""T1/T2. Independent regular raster traversal versus the measured sphere and canonical owners."""
from pathlib import Path
from hashlib import sha256
from time import perf_counter
import argparse
import json
import resource
import sys
import numpy as np
from root_detail import Detail,CLOCK,labels,verify,N,W,H,S,MODE
from root_grid_tests import check,reject


def graph(d):
    from run_candidate import Planet
    from tiles import assemble
    g=d.grid
    p=Planet()
    tok,parent,start,points,z,i,j,km=assemble(p,d.rock)
    n=len(tok)
    assert p.area==d.area
    grid=g.raster()
    assert grid.shape==(H,W)
    # Every mixed-resolution vertex and every centre has independent coordinates.
    loc=np.asarray([g.decode(int(t)) for t in tok])
    assert np.array_equal(loc[:,0],parent) and np.array_equal(loc[:,4],z)
    assert np.array_equal(grid[loc[:,2].astype(int),loc[:,1].astype(int)],tok)
    assert np.array_equal(loc[:,3],np.where(tok<0,S,1))
    vertices=np.array([g.point(int(t)) for t in tok])
    error=float(abs(vertices-points).max())
    assert error<1.e-13
    arcs=2*g.radius*np.arcsin(np.linalg.norm(vertices[i]-vertices[j],axis=1)*.5)
    arc_error=float(abs(arcs-km).max())
    assert arc_error<1.e-9
    to_id=np.full(N*65,-1,dtype=np.int32)
    to_id[tok+N]=np.arange(n)
    raster=to_id[grid+N]
    assert raster.min()==0 and np.array_equal(np.bincount(raster.ravel()),loc[:,3]**2)
    assert np.all(np.bincount(parent,weights=loc[:,3]**2/64)==1.)
    def connections(a,b):
        x,y=a.ravel(),b.ravel()
        mask=x!=y
        return np.minimum(x[mask],y[mask]).astype(np.int64)*n+np.maximum(x[mask],y[mask])
    predicted=np.unique(np.concatenate([connections(raster,np.roll(raster,-1,1)),
        connections(raster[:-1],raster[1:]),connections(raster[0],raster[0,::-1]),
        connections(raster[-1],raster[-1,::-1])]))
    assert np.array_equal(predicted,i.astype(np.int64)*n+j)
    # Check the consumer routine itself rather than only the ideal raster.
    lookup={int(t):k for k,t in enumerate(tok)}
    keys=np.empty(len(i)*2,dtype=np.int64)
    write=0
    for pos,t in enumerate(tok.tolist()):
        for v in set(b for a in g.faces(t).values() for b in a):
            keys[write]=pos*n+lookup[v]
            write+=1
    assert write==2*len(i)
    reverse=j.astype(np.int64)*n+i
    assert np.array_equal(np.sort(keys),np.sort(np.r_[predicted,reverse]))
    coast=(z[i]>0)!=(z[j]>0)
    land=np.where(z[i[coast]]>0,tok[i[coast]],tok[j[coast]]).tolist()
    wet=np.where(z[i[coast]]<=0,tok[i[coast]],tok[j[coast]]).tolist()
    assert set(zip(land,wet))==set(g.ports)
    a,b=parent[i],parent[j]
    fold=abs(a%256-b%256)+abs(a//256-b//256)>1
    mixed=(tok[i]<0)!=(tok[j]<0)
    proof=dict(display=W*H,parents=N,physical=n,refined=len(g.ids),arcs=len(i),mixed=int(mixed.sum()),
        folded=int(fold.sum()),coast=int(coast.sum()),foldedShore=int((fold&coast).sum()),
        farSide=int((fold&(z[i]<=0)&(z[j]<=0)).sum()),elevationError=g.worst,xyzError=error,
        kmError=arc_error,areaM2=d.area*N,routeLocations=len(g.lines),
        raster=sha256(grid.tobytes()).hexdigest(),geometry=sha256(predicted.tobytes()).hexdigest())
    return grid,proof


def readings(d):
    assert len(d.pointers)==len(d.view['recordBindingProfileIds'])
    for name in d.pointers:
        d.records(name)
    assert d.world['projection']==d.places['projection']
    assert d.world['profiles']==d.view['footprints']
    assert sorted(d.by_profile)==d.view['directProfileIds']
    reach=d.rock['z']>0
    assert np.array_equal(d.mesh['drainage']>=0,reach)
    assert np.array_equal(d.mesh['sea']>=0,~reach)
    assert np.array_equal(d.mesh['climate'],d.climate['band'])
    assert (d.climate['value']>=0).all() and (d.climate['value']<=1).all()
    assert set(d.history)==set(labels()[1])
    assert all(v.shape==(12,N) for v in d.history.values())
    assert all(v.shape==(12,N) for v in d.season.values())
    assert np.all(d.season['minK']<=d.season['maxK'])
    assert np.all((d.season['warmSeconds']>=0)&(d.season['warmSeconds']<=d.n*d.dt+1.e-6))
    # No season mean is used to infer coincident water and access.
    site,h,loc,pages=d.water
    masks=site['masks']
    years=d.n*4
    bits=d.clock
    active=np.frombuffer(b''.join(d.active(k) for k in range(N)),np.uint8).reshape(N,-1)
    for begin in range(0,N,512):
        sl=slice(begin,begin+512)
        flood,ocean=[np.unpackbits(bits[:,a,begin//8:(begin+512)//8],axis=1,bitorder='little') for a in (1,2)]
        exact=np.where(reach[sl],1-flood,ocean)
        got=np.unpackbits(active[sl],axis=1,bitorder='little',count=years).T
        assert np.array_equal(got,exact)
    get=lambda idx:np.unpackbits(np.array([np.frombuffer(pages[j],np.uint8) for j in idx]),axis=1,
                                bitorder='little',count=years).astype(bool)
    bank,renewed=[get(masks[k]) for k in ('bank','renewed')]
    liquid=bank|renewed
    assert np.array_equal(liquid.reshape(len(loc),4,d.n).sum(2),np.asarray(site['data']['locallyBacked']))
    assert np.array_equal(d.history['rain'][8:,reach].T,np.asarray(site['data']['rain']))
    assert np.array_equal(d.history['melt'][8:,reach].T,np.asarray(site['data']['thaw']))
    assert np.array_equal(d.history['snow'][8:,reach].T,np.asarray(site['data']['snowEnd']))
    ports=d.read('cells')['landings']
    open_steps=[]
    for a,b,tag,k in ports:
        one,two=a//64,b//64
        assert d.grid.ports[(a,b)]==(tag,k)
        common=(active[one]&active[two]).tobytes()
        open_steps.append(sum(x.bit_count()for x in common))
    lanes=d.places['lanes']
    for name,path in lanes:
        ids=[d.grid.decode(t)[0] for t in path]
        assert all('macroRoutes:'+name in d.by_cell[k] for k in ids)
        all_bits=np.bitwise_and.reduce(active[ids],axis=0)
        live=np.unpackbits(all_bits,bitorder='little',count=years)
        q=d.by_profile['macroRoutes:'+name]['laneWindows']
        scale=q['year']//years
        raw=np.zeros(years,np.uint8)
        for a,b in q['direct']['runs']:
            assert a%scale==b%scale==0
            raw[a//scale:b//scale]=1
        assert np.array_equal(live,raw)
    expected=d.forecast
    assert expected['blockPeaks'].shape==(N,36)
    # Every recorded strong slot, plus all block maxima and genuine missing speeds.
    strong=0
    for ix,value in zip(expected['indices'],expected['values'],strict=True):
        k,slot=divmod(int(ix),1440)
        event=d.wind(k,slot)
        assert event['speedMS']==(value+.5)*.1 and event['peakMS']>=event['speedMS']
        strong+=1
    assert strong==sum(x['windHistory']['strong']['amount'] for x in d.by_profile.values() if 'windHistory' in x)
    return dict(profiles=len(d.pointers),direct=len(d.by_profile),lines=len(lanes),waterSteps=bits.shape[0]*N,
        clockChannels=len(CLOCK),bankSteps=int(bank.sum()),renewedSteps=int(renewed.sum()),
        eitherSteps=int(liquid.sum()),windSlots=strong,structuralWater=int((~reach).sum()),land=len(loc),
        seasonal=sum(v.size for v in d.history.values()),signals=d.climate['value'].size,
        contacts=len(open_steps),coincident=sum(n>0 for n in open_steps),
        minSteps=min(open_steps),maxSteps=max(open_steps))


def sample(d):
    grid=d.grid
    ports=sorted(grid.ports)
    mask=int(np.flatnonzero(grid.rank<0)[0])
    sites={(0,0),(W-1,0),(0,H-1),(W-1,H-1),(1023,500),(1024,500)}
    for t in [*ports[0],*ports[-1],-1-mask,*list(grid.lines)[::997]]:
        _,x,y,n,_=grid.decode(t)
        sites.add((x,y))
        sites.add((x+n-1,y+n-1))
    rows=[]
    for k,(x,y) in enumerate(sorted(sites)):
        step=(d.n*4-1 if k%2 else k*d.n)%(d.n*4)
        slot=(1439 if k%2 else k*40)%1440
        row=d.region(x,y,step=step,slot=slot,history=True)
        a,b=row['cells'][0],row['parents'][0]
        assert row['addressGrid']==[[a['token']]] and b['parent']==a['parent']
        assert row['areaM2']==d.area/64
        assert all(r['km']>0 for r in a['links'])
        rows.append(row)
    x,y=mask%256*8,mask//256*8
    block=d.region(x,y,8,8,records=True)
    assert block['areaM2']==d.area and len(block['cells'])==len(block['parents'])==1
    fine=int(grid.ids[0])
    u=d.region(fine%256*8,fine//256*8,8,8)
    assert len(u['cells'])==64 and len(u['parents'])==1 and u['areaM2']==d.area
    assert abs(sum(v['areaM2']for v in u['cells'])-d.area)<d.area*1.e-13
    end=d.region(0,0,step=d.n*4-1)['parents'][0]
    assert end['realizedWind']['overlap1440']>0 and end['windDuringStep'][-1]['slot']==1439
    other=d.region(0,0,step=d.n*4-1,slot=0)['parents'][0]
    assert other['realizedWind']['overlap1440']==0
    assert end['windDuringStep']==other['windDuringStep'] and end['state']==other['state']
    for row in rows:
        for parent in row['parents']:
            assert sum(v['overlap1440']for v in parent['windDuringStep'])==1440
    raw=json.dumps(rows,allow_nan=False,sort_keys=True,separators=(',',':')).encode()
    return dict(local=len(rows),digest=sha256(raw).hexdigest(),checks=len(block['profiles']),
                unrefined=mask,refined=fine,sharedArea=d.area)


def negatives(d):
    def altered(v):
        return v[:1]+bytes([v[1]^4])+v[2:]
    reject(Detail,d.out,'0'*64)
    reject(verify,altered((d.out/'places.json').read_bytes()),d.pin)
    reject(d.region,W-1,H-1,2,1)
    reject(d.region,0,0,-1,2)
    reject(d.parent,0,-1,10,False)
    reject(d.parent,0,4*d.n,0,False)
    reject(d.parent,2,10,1440,False)
    ids=[k for k in d.pointers if k.startswith('climateBands:')]
    a,b=ids[:2]
    saved=d.pointers[a]
    for j in range(3):
        q=list(saved)
        q[j]=d.pointers[b][j]
        d.pointers[a]=q
        reject(d.records,a)
    d.pointers[a]=saved
    d.records(a)
    for k in ('terrain','observations','chronology','bound/grid','bound/conditional-series'):
        folder,name=k.rsplit('/',1) if '/' in k else ('',k)
        f=Path(MODE)/folder/f'{d.seed}-{name}.npz'
        reject(verify,altered((d.out/f).read_bytes()),d.places['files'][str(f)])
    reject(d.wind,0,-1)
    reject(d.supply,0,-1)
    reject(d.active,-1)
    reject(d.state,-1,0)
    # A caller decorating a local copy cannot edit the cached authoritative rows.
    t=next(iter(d.grid.ports))[0]
    _,x,y,_,_=d.grid.decode(t)
    record=d.region(x,y,records=True)
    identity=json.dumps(record,allow_nan=False)
    first=record['parents'][0]['profileIds'][0]
    record['profiles'][first]['pressure']['profileId']='tampered'
    record['channels'][first].clear()
    record['windScope']['predictabilityRoutes'].clear()
    routes,links=d.lane_evidence
    name=next(iter(routes))
    saved=d.wind_scope([name])
    test=d.wind_scope([name])
    test['byRoute'][name]['strong']['both'].append(-1)
    assert d.wind_scope([name])==saved
    record['units']['channels']['localWaterAccess'].clear()
    record['parents'][0]['water']['measured']['rain'][0]=-1
    assert json.dumps(d.region(x,y,records=True),allow_nan=False)==identity
    # Invalid sparse addresses, speed and alignment must not be interpreted as calm.
    before=d.forecast
    modified=dict(before)
    modified['outside']=before['outside'][:,:35]
    invalid=[modified]
    for key,bad in [('values',171),('indices',-1)]:
        invalid.append({**before,key:np.r_[np.array([bad],dtype=before[key].dtype),before[key]]})
        other='values' if key=='indices' else 'indices'
        invalid[-1][other]=np.r_[np.array([172 if key=='indices' else 0],dtype=before[other].dtype),before[other]]
    for alt in invalid:
        d.forecast=alt
        del d.lane_evidence
        reject(d.wind_scope,[name])
        d.forecast=before
        assert d.wind_scope([name])==saved
    return 28


def run(folder,pin):
    costs={}
    start=perf_counter()
    d=Detail(folder,pin)
    def timed(k,fn,*args):
        t=perf_counter()
        ans=fn(*args)
        costs[k]=perf_counter()-t
        return ans
    costs['open']=perf_counter()-start
    grid,areas=timed('grid',graph,d)
    owners=timed('physical',readings,d)
    samples=timed('sample',sample,d)
    result=dict(pin=d.pin,seed=d.seed,version=d.places['version'],grid=areas,source=owners,
                query=samples,negative=negatives(d),unit=check())
    print(json.dumps(dict(times=costs,maxRSSKiB=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)),file=sys.stderr)
    return result


if __name__=='__main__':
    args=argparse.ArgumentParser(description=__doc__)
    args.add_argument('out',type=Path)
    args.add_argument('--pin',required=True)
    opt=args.parse_args()
    print(json.dumps(run(opt.out,opt.pin),indent=1,allow_nan=False))
