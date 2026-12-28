"""Remeasure the shoreline of the present source. No read of historical route or port layers."""
from pathlib import Path
import numpy as np
from hashlib import sha256
import sys
import json
from environment_join import E,states,Planet,bind,put,read,fingerprint,content
from physical_access import unpack
from approach_run import active,at_clock,KEYS,contraction,surface
from shore_join import grids,verify,clusters,ports,verify_ports,overlaps,shape
from locality import sizes,local,pool
from tiles import digest
from simulation import save

VERSION='lab-synchronous-coast-1'


def landings(t,obs):
    if t.flooded:
        raise ValueError('shore inventory requires a complete bank')
    wet=(obs['open'][8:,t.parent[t.water]]>0)&(obs['lake'][8:,t.parent[t.bank]]==0)
    return dict(pairs=t.portToken,wet=wet,area=t.area,sea=t.oceanId,access=t.hinterland,
                km=t.coastDistance,slope=t.shoreSlope)


def banks(p,out,row,item):
    m,x,obs,_,f,_,proof=bind(p,out,row)
    cert=item['certificate']
    assert item['origin']==row['origin']==cert['origin']==fingerprint(m) and cert['ledger']==fingerprint(proof)
    s=m['seed']
    b=out/m['mode']/'bound'
    payload=(b/f'{s}-environment.json').read_bytes()
    source=json.loads(payload)
    assert source['certificate']==cert and sha256(payload).hexdigest()==item['input']
    coord=unpack(b/f'{s}-grid.npz')
    kin=read(out/f'{s}-kinship.json')
    assert fingerprint(kin)==cert['kinship'] and kin['z']==digest(x['z']) and kin['seed']==s
    assert content(coord)==item['coordinates']==source['coordinates']
    t=surface(p,x,obs)
    contraction(t,p)
    assert np.array_equal(coord['body'],t.body) and np.array_equal(coord['sea'],t.sea)
    return m,obs,coord,t,kin,active(f['tick'],t.liquid),b


def locate(p,t,kin,bank,coord):
    main={a['anchorCell'] for a in kin['continents']}
    island={a['anchor'] for a in kin['islands']}
    assert not (main&island) and main|island==set(t.body[t.body>=0])
    mesh,_=grids(p,t)
    rows=mesh.distance(main)
    verify(t,rows,main)
    rank=clusters(rows,main)
    scale=local(rows,*sizes(kin,bank))
    groups=pool(scale,main)
    footprint=overlaps(groups,kin)
    assert not any(v['intersections'] for v in overlaps(groups,dict(A=[],B=[])))
    entries=ports(t,coord,bank,rank,main)
    verify_ports(entries,bank)
    # Keep only the actual edges that formed each compact group.
    edges=[r for r in scale if r['common']]
    records=[shape(g,edges,t,coord) for g in groups]
    assert [g['id'] for g in groups]==[r['archipelagoId'] for r in records]
    return main,dict(rows=rows,rank=rank,scale=scale,groups=groups,intersection=footprint,
                     coastContacts=entries,archipelagoGeometry=records)


def scan(p,out,row,item):
    m,obs,coord,t,kin,opened,b=banks(p,out,row,item)
    bank=landings(t,obs)
    n=m['steps']
    s=m['seed']
    main,packet=locate(p,t,kin,bank,coord)
    data,entries,counts,checks=at_clock(p,t,packet,packet['rank'],packet['groups'],main,bank,
                                       opened,n,m['forcing']['seconds'])
    link=data['link']
    sky=opened[:,t.parent[t.water]]
    dry=opened[:,t.parent[t.bank]]
    # All refined landings, all intervals. The reference does not depend on graph contraction.
    assert np.array_equal(dry&sky,(data['signals'][link].T&1)>0)
    assert np.array_equal((dry&sky)[n-1::n],bank['wet'])
    assert sorted(v['coastalNodeId'] for v in entries)==sorted(v['coastalNodeId'] for v in packet['coastContacts'])
    packet.update(origin=row['origin'],version=VERSION,seed=s,certificate=item['certificate'],
        environment=item['input'],coordinates=item['coordinates'],labels=list(KEYS),
        seconds=m['forcing']['seconds'],length=4*n,bank=content(bank),observation=content(data),entries=entries)
    save(str(b/f'{s}-berths.npz'),**bank)
    save(str(b/f'{s}-coast.npz'),**data)
    sha=put(b/f'{s}-coast.json',packet)
    report=dict(seed=s,origin=row['origin'],version=VERSION,sha=sha,environment=item['input'],
        observations=packet['observation'],source=packet['bank'],mode=m['mode'],n=n,
        contacts=len(entries),landings=len(link),macro=len(data['contacts']),groups=len(packet['groups']),
        rank=len(packet['rank']),edges=len(packet['rows']),checks=checks,
        geologicalLinks=sum(bool(r['intersections']) for r in packet['intersection']),
        overlaps=fingerprint(packet['intersection']),members=fingerprint(packet['groups']),
        geometry=fingerprint(packet['rows']),counts=counts)
    print(s,m['mode'],len(link),len(entries),len(packet['groups']),counts['open']['steps'],file=sys.stderr,flush=True)
    return report


if __name__=='__main__':
    out=Path(sys.argv[1])
    ids=[int(k) for k in sys.argv[2:]] or list(range(5))
    p=Planet()
    cases=states()
    receipts=read(E/'environments.json')
    print(json.dumps([scan(p,out,cases[i],receipts[i]) for i in ids],indent=1,allow_nan=False))
