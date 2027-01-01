"""Read the signed sea, all shores, and separately the actual landings, on the saved mixed grid."""
import numpy as np
from join5 import EVIDENCE,read,fingerprint
from certified5 import frozen
from tiles import surface,N,LIMIT,arc,digest
from proof4 import unpack


def measured(p,q,s):
    from join5 import REPEATS
    cert=REPEATS.get(s) or read(EVIDENCE/f'{s}.json')[0]
    m,x,obs,_,_=frozen(p,q,cert)
    folder=q/'network'/m['mode']
    def source(name):
        return read(folder/f'{s}-{name}.json')
    bodies,receipt,index=map(source,('identity','cuts','summary'))
    root=read(q/'cross'/f'{s}.json')[0]
    if not (root['survey']==fingerprint(index) and root['origin']==cert['id']==index['physical']
            and index['inventory']==fingerprint(receipt) and receipt['certificate']==fingerprint(bodies)
            and bodies['seed']==s and digest(x['z'])==bodies['z']):
        raise ValueError('incompatible inventory')
    t=surface(p,x,obs)
    bank=unpack(folder/f'{s}-ports.npz')
    possible=(obs['open'][8:,t.parent[t.water]]>0)&(obs['lake'][8:,t.parent[t.bank]]==0)
    for k,data in (('pairs',t.portToken),('wet',possible),('area',t.area),('sea',t.oceanId),
                   ('access',t.hinterland),('km',t.coastDistance),('slope',t.shoreSlope)):
        if not np.array_equal(bank[k],data):
            raise ValueError('unexpected port '+k)
    assert index['shores']==len(t.portToken)
    with np.load(q/'projection'/m['mode']/f'{s}-addresses.npz') as mapped:
        assert np.array_equal(t.body,mapped['body'])
    return t,bank,bodies,cert['id'],m
