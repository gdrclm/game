"""Versioned read-only laboratory handoff. No browser, camera or display coordinates upstream."""
import json
from hashlib import sha256
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import numpy as np
from lab5 import VERSION,HOME
from ledger5 import content,NAMES
from replay5 import receipt
from certified5 import frozen
from join5 import EVIDENCE,ALL,REPEATS
from handoff4 import edge_check,units
from proof4 import fingerprint,read,unpack
from tiles import surface,N
from local5 import FIELDS
from simulation import Planet,DAY,season_signature

WIRE='atlas5-measurements-1'


def binary(folder,meta,columns):
    root=folder/'mesh.bin'
    layout={}
    h=sha256()
    pos=0
    with root.open('wb') as pipe:
        for name,values in columns.items():
            assert np.isfinite(values).all()
            assert values.dtype.str in ('<i4','<f8','|u1')
            raw=np.ascontiguousarray(values).view('u1').reshape(-1)
            assert pos%values.itemsize==0
            layout[name]=dict(type=values.dtype.str,shape=values.shape,offset=pos,bytes=len(raw))
            pipe.write(raw)
            pos+=len(raw)
            h.update(raw)
    payload=dict(**meta,layout=layout)
    manifest=json.dumps(payload,allow_nan=False,separators=(',',':'),sort_keys=True).encode()
    h.update(manifest)
    wire=h.hexdigest()
    data=subprocess.run(['node',HOME/'bridge5.cjs',root,wire],input=manifest,
                        stdout=subprocess.PIPE,check=True)
    tested=json.loads(data.stdout)
    assert tested['digest']==wire and tested['version']==meta['version'] and tested['seed']==meta['seed']
    assert tested['identity']==meta['identity'] and tested['untouched'] and not tested['integrated']
    return tested


def expose(p,q,s):
    rec=REPEATS.get(s) or read(EVIDENCE/f'{s}.json')[0]
    m,x,o,w,_=frozen(p,q,rec)
    k=m['mode']
    def fetch(name,tail=''):
        return q/name/k/f'{s}{tail}'
    parcel=read(fetch('projection','.json'))
    root=read(q/'cross'/f'{s}.json')[0]
    assert root['origin']==rec['id']==parcel['physical']
    address=unpack(fetch('projection','-addresses.npz'))
    local=unpack(fetch('local','.npz'))
    assert parcel['local']==content(local) and parcel['coordinates']==content(address)
    path=q/'repeat' if s in REPEATS else q
    tag=path/k/str(s)
    binding,ledger=receipt(tag,m,o,w,pinned=root['ledger'])
    t=surface(p,x,o)
    edge=edge_check(t,p)
    assert np.array_equal(t.parent[t.address(t.tokens)],t.parent)
    assert np.array_equal(address['sea'],t.sea)
    assert np.array_equal(address['climate'],local['band'])
    assert np.array_equal(address['drainage']>=0,x['z']>0)
    weights=np.where(t.tokens<0,1.,1/64)
    def back(data):
        return np.bincount(t.parent,weights=weights*data)
    assert np.all(back(1.)==1.)
    zerr=float(np.max(abs(back(t.z)-x['z'])))
    assert zerr<1.e-13
    cols=units()
    cols['temperature']=['K','step mean']
    assert sorted(cols)==m['fields']
    # Channel units are explicit. Child observations refer to one parent, never 64 copies of a stock.
    climate=np.column_stack([local['value'][:,j] for j in range(len(FIELDS))])
    hist=np.stack([o[key] for key in m['fields']])
    scalars=np.stack((x['share'],x['q'],x['z']))
    thermals=np.stack([w[v] for v in ('minK','maxK','warmSeconds')])
    fields=dict(z=t.z.astype('<f8',copy=False),macro=scalars.astype('<f8',copy=False),
                pressureAndRhythm=climate.astype('<f8',copy=False),observations=hist.astype('<f8',copy=False),
                thermal=thermals.astype('<f8',copy=False))
    def integers(name,arr):
        v=np.asarray(arr,dtype='<i4')
        assert np.array_equal(arr,v)
        fields[name]=v
    for name,value in [('token',t.tokens),('parent',t.parent),('ancestor',x['major']),('drainTo',x['down']),
                       ('drainEnd',x['basins']),*address.items()]:
        integers(name,value)
    fields['clock']=ledger['tick']
    labels=dict(protocol=WIRE,version=VERSION,seed=s,identity=rec['id'],size=len(t.tokens),macro=N,
        areaM2=p.area,mesh=m['mesh'],flow=m['flow']['wind'],columns=cols,
        seasonKeys=m['fields'],timing=['minK','maxK','warmSeconds'],localKeys=FIELDS,
        steps=m['steps'],seconds=90*DAY/m['steps'],observedYear=3,events=NAMES,order='little',
        ownerDigest=parcel['input'],schedule=root['ledger'],local=parcel['local'],
        addresses=parcel['coordinates'],timeline=m['windows'],stages=[r['source'] for r in m['seasons']])
    with TemporaryDirectory() as where:
        report=binary(Path(where),labels,fields)
    assert fingerprint(m)==rec['id'] and season_signature(x)==m['staticHash']
    assert report['allObservations']==hist.size and report['allPositions']==len(t.tokens)
    return dict(seed=s,origin=rec['id'],binding=fingerprint(binding),geometry=edge,regionalError=zerr,
                local=labels['local'],units=fingerprint(cols),handoff=report)


if __name__=='__main__':
    q=Path(sys.argv[1])
    roots=tuple(map(int,sys.argv[2:])) or ALL
    p=Planet()
    print(json.dumps([expose(p,q,s) for s in roots],allow_nan=False,indent=1))
