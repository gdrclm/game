"""G8/G9. Compare the third-year site observations with their signed producers."""
import argparse
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
import numpy as np
from root_detail import Detail,S,site_units


def distance(num,count):
    if count==0:
        if num!=0:
            raise ValueError('distance without exposure')
        return None
    if not (np.isfinite(num) and num>=0 and count>0):
        raise ValueError('invalid access support')
    return num/count


def unit():
    a=site_units()
    assert len(a)==28 and all(len(v)==2 for v in a.values())
    assert 'end' in a['snowEnd'][0] and 'end' not in a['snowfall'][0]
    assert a['onsets'][0]=='runs' and a['dryGap'][0]=='steps'
    for k in ('pathKmTicks','newKmTicks'):
        assert a[k][0]=='km steps'
    assert distance(0,0) is None and distance(0,2)==0 and distance(9,3)==3
    for v in ((1,0),(0,-1),(-1,1),(float('nan'),1)):
        try:
            distance(*v)
        except ValueError:
            continue
        raise AssertionError('missing negative control')
    a['rain'][0]='mutated'
    assert site_units()['rain'][0]=='kg/m2 per quarter'


def check(d):
    site,_,loc,pages=d.water
    z=np.array(list(loc))
    n=d.n
    a={k:np.asarray(v) for k,v in site['data'].items()}
    assert a.keys()==site_units().keys()
    def exact(k,u):
        assert np.array_equal(a[k],u),k
    for k,h in dict(rain='rain',thaw='melt',snowfall='snowfall',snowEnd='snow',
                    sublimated='sublimation',flooded='inundated',opportunity='airDeficit',
                    exchanged='evap',film='filmEvap',lake='lakeEvap').items():
        exact(k,d.history[h][8:,z].T)
    np.testing.assert_allclose(a['film']+a['lake'],a['exchanged'],rtol=1.e-12,atol=0.)
    assert np.all(a['exchanged']<=a['opportunity'])
    down=d.rock['down'][z]
    outlet=(down>=0)&(d.rock['z'][down]<=0)
    # A stream can cross many faces but it leaves its land body only once.
    exact('exit',np.where(outlet[:,None],d.history['terminal'][8:,z].T,0.))
    clock=d.arrays('chronology',['warmDryOut','warmDryRenewed'],False)
    for k,key in (('channel','warmDryOut'),('refill','warmDryRenewed')):
        exact(k,clock[key][:,z].T)
        exact('exitWarm' if k=='channel' else 'exitRenewed',np.where(outlet[:,None],a[k],0.))
    assert np.all(a['refill']<=a['channel'])
    # Unreachable paths are +inf in the distance producer, not a local journey.
    # This producer is opened separately from finite local arrays.
    paths={}
    examples=[]
    with np.load(BytesIO(d.raw('access','.npz')),allow_pickle=False) as u:
        for k,r in dict(dry='dry',flowing='movement',anyLocal='local',bank='direct',
                        renewed='newLocal',paths='network',newPaths='newPath').items():
            exact(k,u[r][:,z].T)
        for key,source,num in [('paths','networkKm','pathKmTicks'),('newPaths','newPathKm','newKmTicks')]:
            mean=u[source][:,z].T
            ok=a[key]>0
            assert np.array_equal(np.isposinf(mean),~ok)
            assert np.all(np.isfinite(mean[ok])) and np.all(mean[ok]>=0)
            exact(num,np.where(ok,mean,0.)*a[key])
            groups={'noPath':~ok,'atSource':ok&(mean==0),'reached':ok&(mean>0)}
            paths[key]={k:int(mask.sum()) for k,mask in groups.items()}
            for name,mask in groups.items():
                if not mask.any():
                    continue
                j,t=map(int,np.argwhere(mask)[0])
                k=int(z[j])
                # All 64 display positions have a single water support.
                block=d.region(k%256*S,k//256*S,S,S,step=t*n)
                assert len(block['parents'])==1 and block['units']['site']==site_units()
                row=block['parents'][0]
                assert row['parent']==k
                m=row['water']['measured']
                value=distance(m[num][t],m[key][t])
                if name=='noPath':
                    assert value is None
                else:
                    assert abs(value-mean[j,t])<=1.e-12*max(1.,value)
                examples.append(dict(path=key,case=name,cell=k,quarter=t,steps=m[key][t],
                                     km=value,points=len(block['cells'])))
    # Reconstruct runs across the four quarter boundaries as one measured year.
    bits=lambda name:np.unpackbits(np.array([np.frombuffer(pages[j],np.uint8)
           for j in site['masks'][name]]),axis=1,bitorder='little',count=4*n).astype(bool)
    bank,renewed=bits('bank'),bits('renewed')
    assert not renewed[:,::n].any()
    wet=bank|renewed
    exact('locallyBacked',wet.reshape(len(z),4,n).sum(2))
    exact('onsets',wet[:,0].astype(int)+(wet[:,1:]&~wet[:,:-1]).sum(1))
    for start in range(0,len(z),256):
        sl=slice(start,start+256)
        dry=np.unpackbits(np.array([np.frombuffer(d.active(int(k)),np.uint8) for k in z[sl]]),
                          axis=1,bitorder='little',count=4*n).astype(bool)
        available=wet[sl]
        assert not np.any(available&~dry)
        for name,flag in [('localRun',available),('dryGap',dry&~available)]:
            times=np.arange(1,4*n+1)
            span=times-np.maximum.accumulate(np.where(flag,0,times),axis=1)
            assert np.array_equal(span.max(1),a[name][sl])
    sea=int(np.flatnonzero(d.rock['z']<=0)[0])
    assert d.supply(sea,0) is None
    return dict(seed=d.seed,pin=d.pin,land=len(loc),keys=len(a),observations=len(loc)*n*4,
        quarters=4*len(loc),paths=paths,examples=examples,exitSites=int(outlet.sum()),
        positiveWithoutRenewal=int(((a['channel']>0)&(a['refill']==0)).sum()),
        snowEnding=int((a['snowEnd']>0).sum()),coldStockWithoutMelt=int(
            ((a['snowEnd']>0)&(a['thaw']==0)).sum()),seaWithoutLandRecord=sea,
        units=sha256(json.dumps(site_units(),sort_keys=True).encode()).hexdigest())


if __name__=='__main__':
    args=argparse.ArgumentParser(description=__doc__)
    args.add_argument('out',type=Path,nargs='?')
    args.add_argument('--pin')
    opt=args.parse_args()
    unit()
    if opt.out:
        print(json.dumps(check(Detail(opt.out,opt.pin)),allow_nan=False,indent=1))
