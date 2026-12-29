"""Independent, source-to-sink and packed-clock checks on whole basin populations."""
from pathlib import Path
import numpy as np
from copy import deepcopy
import sys
import json
from coast_outlets import (E,read,sha256,content,states,Planet,load,balance,joins,reach,
                           masks,require,VERSION,R,NAMES)
from proof4 import unpack


def concordance(p,x,coord,rows,arr):
    z=x['z']
    route=x['down']
    owner=arr['owner']
    by={r['bank']:r for r in rows}
    keys=set(by)
    assert len(keys)==len(rows)
    require(np.array_equal(arr['bank'],[r['bank'] for r in rows]) and
            np.array_equal(arr['contact'],[r['contact'] for r in rows]),'different witnesses')
    counts={k:0 for k in keys}
    furthest={k:0. for k in keys}
    longest=0
    worst=0.
    m=0
    for start in np.flatnonzero(z>0):
        k=start
        steps=0
        length=0.
        while route[k]>=0 and z[route[k]]>0:
            end=route[k]
            assert end in p.neighbors[k] and z[end]<z[k] and coord['drainage'][k]==coord['drainage'][end]
            u,v=p.xyz[k],p.xyz[end]
            length+=np.arctan2(np.linalg.norm(np.cross(u,v)),u@v)*R/1000
            k=end
            steps+=1
        worst=max(worst,abs(length-arr['distance'][start]))
        if route[k]>=0:
            require(owner[start]==k and k in by and route[k]==by[k]['water'],'wrong terminal bank')
            counts[k]+=1
            furthest[k]=max(furthest[k],length)
            longest=max(longest,steps)
            m+=1
        else:
            require(owner[start]<0,'interior outlet')
    require(worst<=1.e-8 and np.all(owner[z<=0]<0),'witness distance')
    for k,item in by.items():
        require(counts[k]==item['area'] and abs(furthest[k]-item['km'])<=1.e-8
                and owner[item['head']]==k,'inconsistent branch')
    return dict(cells=m,chain=longest,residualKm=float(worst))


def calendar(packet,ledger,g,rows,n,obs,area):
    index=np.asarray([r['contact'] for r in rows])
    bank=np.array([r['bank'] for r in rows])
    dest=np.array([r['water'] for r in rows])
    assert np.array_equal(g['contacts'][index,:2],np.stack((bank,dest),1))
    owners={r['coastalNodeId']:r for r in packet['coastContacts']}
    for r in rows:
        k=r['contact']
        assert np.any(g['link'][owners[r['coast']]['rows']]==k)
    for k,raw in [('kg',obs['terminal'][8:]),('warmKg',ledger['warmDryOut']),('renewalKg',ledger['warmDryRenewed'])]:
        require(np.array_equal(raw[:,bank].T*area,np.array([r[k] for r in rows])),'per-bank mass')
    fields=['warmFlow','newFlow','open','overlap','newOpen','newAccess','newCore']
    actual=np.zeros((len(fields),len(bank),4),np.int64)
    t=ledger['tick']
    for start in range(0,4*n,40):
        stop=min(start+40,4*n)
        opened=np.unpackbits(t[start:stop],axis=2,bitorder='little').astype(bool)
        _,flood,ocean,_,flow,fresh=opened.transpose(1,0,2)
        exposed=~flood[:,bank]
        wet=ocean[:,dest]
        signal=g['signals'][index,start:stop].T
        move=flow[:,bank]&exposed
        new=fresh[:,bank]&exposed
        joint=np.array([move,new,exposed&wet,move&wet,new&wet,new&((signal&2)>0),new&((signal&32)>0)])
        for season in range(start//n,(stop-1)//n+1):
            sl=slice(max(0,season*n-start),(season+1)*n-start)
            actual[:,:,season]+=joint[:,sl].sum(1)
    for i,k in enumerate(fields):
        require(np.array_equal(actual[i],[r[k] for r in rows]),'misaligned '+k)
    return int(4*n*len(bank))


def rejects(p,ctx,rows):
    m,x,obs,ledger,g,packet,coord,source=ctx
    z=x['z']
    down=x['down']
    bank=np.array([r['bank'] for r in rows])
    idx=np.array([r['contact'] for r in rows])
    dest=down[bank]
    kinds={r['riverBasinId']:r['basinType'] for r in source['groups']['riverBasins']}
    evidence=[dict(**r,kind=kinds[r['id']]) for r in source['water']]
    cases=[]
    def reject(name,fn,*a):
        try:
            fn(*a)
        except ValueError:
            cases.append(name)
            return
        raise RuntimeError('unexpected success '+name)
    wrong=down.copy()
    wrong[bank[0]]=bank[0]
    reject('loop',reach,p,z,wrong,x['basins'],coord['drainage'])
    wrong=x['basins'].copy()
    wrong[bank[-1]]=bank[-1]
    reject('basin',reach,p,z,down,wrong,coord['drainage'])
    reject('missing',balance,rows[1:],evidence)
    reject('repeated',balance,rows+[rows[0]],evidence)
    for k in ('kg','warmKg','renewalKg'):
        pos=np.argmax([max(r[k]) for r in rows])
        copy=deepcopy(rows[pos])
        copy[k]=[0.]*4
        reject(k,balance,rows[:pos]+[copy]+rows[pos+1:],evidence)
    corrupt={**g,'contacts':g['contacts'].copy()}
    corrupt['contacts'][idx[0]]=g['contacts'][idx[-1]]
    reject('duplicate contact',joins,corrupt,packet,bank,dest,len(z))
    fake=deepcopy(packet)
    fake['entries'][0]['root']=-1-len(z)
    reject('core',joins,g,fake,bank,dest,len(z))
    reject('swapped',joins,g,packet,bank,np.roll(dest,1),len(z))
    signal=g['signals'][idx].copy()
    signal[0,0]^=1
    reject('wet window',masks,ledger,bank,dest,signal,m['steps'])
    return cases


def check(out,p,item,source,record,evidence):
    base,ctx=load(out,p,item,source,record)
    m,x,o,ledger,g,packet,coord,data=ctx
    path=base/str(m['seed'])
    raw=Path(str(path)+'-mouth.json').read_bytes()
    receipt=json.loads(raw)
    arr=unpack(str(path)+'-mouth.npz')
    require(content(arr)==receipt['signature'] and sha256(raw).hexdigest()==evidence['sha']
        and receipt['origin']==item['origin'] and receipt['version']==VERSION and
        all(receipt[k]==evidence[k] for k in receipt if k!='mouths'),'source link')
    rows=receipt['mouths']
    metrics=concordance(p,x,coord,rows,arr)
    times=calendar(packet,ledger,g,rows,m['steps'],o,p.area)
    negative=rejects(p,ctx,rows)
    print(m['seed'],m['mode'],times,len(negative),flush=True,file=sys.stderr)
    return dict(sha=evidence['sha'],seed=item['seed'],origin=item['origin'],**metrics,ticks=times,rejected=negative)


if __name__=='__main__':
    out=Path(sys.argv[1])
    p=Planet()
    cases=list(zip(states(),read(E/'environments.json'),read(E/'environment-shores.json'),read(E/'coast-outlets.json'),strict=True))
    ids=list(map(int,sys.argv[2:])) or range(len(cases))
    print(json.dumps([check(out,p,*cases[j]) for j in ids],indent=1,allow_nan=False))
