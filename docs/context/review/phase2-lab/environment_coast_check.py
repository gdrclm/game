"""Independent clock, grouping, origin and negative checks for both resolutions of the coast."""
from copy import deepcopy
from pathlib import Path
import numpy as np
import sys
import json
from hashlib import sha256
from environment_shores import (VERSION,read,E,banks,states,Planet,landings,unpack,
                                content,fingerprint,KEYS,verify_ports,overlaps,shape,verify)
from approach import reference
from approach_run import summary_table,coastal_roots,labels,windows


def require(ok,label):
    if not ok:
        raise ValueError('incompatible coast '+label)


def aligned(m,cert,packet,record,bank,grid):
    require(packet['certificate']==cert and packet['version']==record['version']==VERSION and
        packet['labels']==list(KEYS) and packet['seed']==record['seed']==m['seed'] and
        packet['origin']==cert['origin']==record['origin']==fingerprint(m) and
        packet['environment']==record['environment'] and record['mode']==m['mode'],'source')
    require(packet['length']==4*record['n']==4*m['steps'] and packet['seconds']==m['forcing']['seconds'],'clock')
    require(set(grid)=={'root','signals','link','contacts'} and
        set(bank)=={'pairs','wet','area','sea','access','km','slope'} and
        content(grid)==packet['observation']==record['observations'] and
        content(bank)==packet['bank']==record['source'],'payload')
    require(fingerprint(packet['rows'])==record['geometry'] and
            fingerprint(packet['intersection'])==record['overlaps'] and
            fingerprint(packet['groups'])==record['members'],'geometry')
    require(len(packet['entries'])==record['contacts'] and len(grid['contacts'])==record['macro']
            and len(grid['link'])==record['landings'] and len(packet['groups'])==record['groups'],'coverage')


def profiles(packet,bank,grid,t):
    cards=packet['coastContacts']
    verify_ports(cards,bank)
    n=packet['length']//4
    dt=packet['seconds']
    idx=grid['link']
    require(idx.min()==0 and np.array_equal(np.unique(idx),np.arange(len(grid['contacts']))),'contact domain')
    require(np.array_equal(grid['contacts'][idx,:2],np.stack([t.parent[t.bank],t.parent[t.water]],1)),'parent link')
    require(np.array_equal(bank['pairs'],t.portToken) and np.array_equal(grid['contacts'][idx,3],bank['area']),'landing')
    require(grid['signals'].shape==(len(grid['contacts']),4*n) and grid['signals'].dtype==np.uint8,'time support')
    cross={}
    for group in packet['groups']:
        for member in group['members']:
            key=(group['sea'],member)
            require(key not in cross,'group overlap')
            cross[key]=group['id']
    seen=set()
    for item,record in zip(cards,packet['entries'],strict=True):
        owner=item['sourceAccess']
        loc=(int(bank['sea'][item['rows'][0]]),item['area'])
        require(record['coastalNodeId']==item['coastalNodeId'] and record['access']==owner
                and record['rank']==item['islandGroupId'] and record['local']==cross.get(loc)
                and item['trace']==record['contactTable'] and
                record['root']==t.tokens[grid['root'][owner]],'access identity')
        if loc in cross:
            seen.add(loc)
        signal=np.bitwise_or.reduce(grid['signals'][np.unique(idx[item['rows']])],axis=0)
        for k,name in enumerate(KEYS):
            mask=signal&(1<<k)>0
            ref=windows(mask)
            ref.pop('intervals')
            ref.update(perSeason=mask.reshape(4,n).sum(1).tolist(),hours=ref['count']*(dt/3600.))
            require(ref==record[name],'profile '+name)
    require(set(cross)==seen,'absent group')
    return len(cards)*len(KEYS)*4*n


def reject(packet,bank,grid,t):
    count=0
    for name in ('shift','duplicate','cross','row','clock','anchor','group'):
        q=deepcopy(packet)
        sig=grid.copy()
        card=q['coastContacts'][0]
        record=q['entries'][0]
        if name=='shift':
            sig['link']=np.roll(grid['link'],1)
        elif name=='duplicate':
            q['coastContacts'][-1]=deepcopy(card)
        elif name=='cross':
            sig['contacts']=grid['contacts'].copy()
            sig['contacts'][0,3]=-123
        elif name=='row':
            card['rows'][0]=q['coastContacts'][1]['rows'][0]
        elif name=='clock':
            record['otherBody']['perSeason'][2]+=1
        elif name=='anchor':
            record['root']=-99999999
        else:
            record['local']='archipelago_external'
        try:
            profiles(q,bank,sig,t)
        except ValueError:
            count+=1
        else:
            raise RuntimeError('accepted '+name)
    return count


def actual_time(p,t,wet,main,packet,g):
    # Independently solve the graph at every distinct open mask. No use of selected routes.
    roots,_=coastal_roots(t)
    require(np.array_equal(roots,g['root']),'inland support')
    fine=np.stack([t.bank,t.water,roots[t.hinterland],t.area,np.isin(t.area,list(main)),
                   labels(packet['rank'],t),labels(packet['groups'],t)],1)
    expected=fine.copy()
    expected[:,:3]=t.parent[expected[:,:3]]
    require(np.array_equal(expected,g['contacts'][g['link']]),'ownership')
    packed=np.packbits(wet,axis=1)
    _,when,seq=np.unique(packed,axis=0,return_index=True,return_inverse=True)
    require(np.array_equal(g['signals'][:,when][:,seq.ravel()],g['signals']),'unstable connectivity')
    for j in when:
        actual=reference(p.i,p.j,t.liquid,g['contacts'],wet[j])
        require(np.array_equal(actual,g['signals'][:,j]),'wet path')
    for j in np.unique([0,len(wet)-1,wet.sum(1).argmin(),wet.sum(1).argmax()]):
        full=reference(t.i,t.j,t.z<=0,fine,wet[j,t.parent])
        require(np.array_equal(full,g['signals'][g['link'],j]),'refinement')
    return len(when)


def stored(p,out,row,item,record):
    m,obs,coord,t,kin,wet,path=banks(p,out,row,item)
    seed=m['seed']
    raw=(path/f'{seed}-coast.json').read_bytes()
    packet=json.loads(raw)
    require(sha256(raw).hexdigest()==record['sha'] and item['input']==record['environment']
            and packet['coordinates']==item['coordinates'],'files')
    bank=unpack(path/f'{seed}-berths.npz')
    g=unpack(path/f'{seed}-coast.npz')
    aligned(m,item['certificate'],packet,record,bank,g)
    require(content(landings(t,obs))==record['source'],'banks')
    counts=summary_table(g['signals'],np.bincount(g['link']),packet['seconds'])
    require(counts==record['counts'],'measurements')
    main={a['anchorCell'] for a in kin['continents']}
    verify(t,packet['rows'],main)
    groups=packet['groups']
    require(overlaps(groups,kin)==packet['intersection'],'kinship')
    edges=[r for r in packet['scale'] if r['common']]
    require([shape(a,edges,t,coord) for a in groups]==packet['archipelagoGeometry'],'membership')
    return m,coord,t,kin,wet,main,packet,bank,g


def audit(p,out,row,item,record):
    m,coord,t,kin,wet,main,q,bank,g=stored(p,out,row,item,record)
    tests=profiles(q,bank,g,t)
    negative=reject(q,bank,g,t)
    for k in ('clock','wrongSource','trace','family','swap'):
        candidate=deepcopy(q)
        grids=g.copy()
        if k=='clock':
            candidate['seconds']*=2
        elif k=='wrongSource':
            candidate['origin']=''
        elif k=='trace':
            grids['signals']=g['signals'].copy()
            grids['signals'][0,0]^=1
        elif k=='family':
            candidate['intersection']=[]
        else:
            candidate['labels'][:2]=candidate['labels'][:2][::-1]
        try:
            aligned(m,item['certificate'],candidate,record,bank,grids)
        except ValueError:
            negative+=1
        else:
            raise RuntimeError('accepted '+k)
    masks=actual_time(p,t,wet,main,q,g)
    return dict(seed=m['seed'],origin=record['origin'],mode=m['mode'],coast=record['sha'],
        uniqueMasks=masks,negative=negative,groupFlags=tests,landingTimes=len(g['link'])*len(wet),
        singleMaskSteps=len(wet)-masks,tests=record['macro']*masks*8)


if __name__=='__main__':
    out=Path(sys.argv[1])
    ids=[int(k) for k in sys.argv[2:]] or list(range(5))
    p=Planet()
    cases=states()
    receipts=read(E/'environments.json')
    records=read(E/'environment-shores.json')
    results=[]
    for i in ids:
        result=audit(p,out,cases[i],receipts[i],records[i])
        print(result,file=sys.stderr,flush=True)
        results.append(result)
    print(json.dumps(results,indent=1,allow_nan=False))
