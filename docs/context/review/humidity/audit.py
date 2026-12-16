"""Aggregate fixed-cell interventions, never redefining the cohorts after a change."""
import csv
import gzip
import json
import sys
from pathlib import Path
from hashlib import sha256
import numpy as np
from scipy.ndimage import distance_transform_cdt

HERE = Path(__file__).resolve().parent
PINS = json.loads((HERE.parent/'procedural/results.json').read_text())['pairs']
A = np.asarray


def distance(target):
    return distance_transform_cdt(~target.reshape(128,256),metric='chessboard').ravel()


def possible(source):
    # All nearest-integer cells reachable by any unit direction in four samples.
    # No vertex of a half-integer box lies on an integer-radius circle.
    y,x=np.indices((128,256))
    reachable=source.copy().reshape(y.shape)
    for dx in range(-4,5):
        for dy in range(-4,5):
            near = sum(max(0,abs(d)-.5)**2 for d in (dx,dy))
            far = sum((abs(d)+.5)**2 for d in (dx,dy))
            if any(near<j*j<far for j in (1,2,3,4)):
                reachable |= source[(y+dy).clip(0,127)*256+(x+dx).clip(0,255)]
    return reachable.ravel()


def read(pin,folder):
    seed=pin['seed']
    raw=gzip.decompress((HERE/'readings'/f'{seed}-humidity.json.gz').read_bytes())
    d=json.loads(raw)
    r=json.loads((folder/f'{seed}.json').read_bytes())
    assert sha256(raw).hexdigest()==r['sha256'] and r['seed']==seed==d['seed']
    assert d['macroSeed']==pin['streams']['macroGeographySeed']
    assert d['inputIds']==['oceanConnectivityMaskField','coastalShelfDepthField','marineInvasionField']
    lat,ocean,shelf,inlet,stock=A(d['source']).T
    stage,z,mountain=A(d['terrain']).T
    stage=stage>.35
    land=A(d['final'],bool)
    prior=A(d['firstLand'],bool)
    assert np.array_equal(stage,ocean==0)
    assert np.array_equal(prior,A(d['firstOcean'])==0)
    wet=A(r['baseline']['wet'])
    hit=A(r['baseline']['firstHit'])
    ext=r['edits']['extended']
    long=A(ext['firstHit'])
    missing=(stock==0)&(A(d['sampleValues']).reshape(-1,4)==0).all(1)
    assert np.array_equal(missing,hit<0)
    assert np.array_equal(long[~missing],hit[~missing])
    # Test the zero-source premise itself, not just the distance proxy.
    assert wet[missing].max()<=.131 and max(A(ext['wet'])[missing])<.34
    barrier,wall,_,shadow,boost,actual=A(d['shadow']).T
    _,_,noise,vapor,before=A(d['transport']).T
    assert np.array_equal(actual,wet) and np.array_equal(vapor,r['baseline']['humidity'])
    temp=A(d['thermal'])
    cold=(temp<.28)&(A(d['forms'])==8)
    warm=(temp>=.76)&(wet>=.52)
    dist=distance(~land)
    ds=distance(stock>0)
    feasible=possible(stock>0)
    assert np.all(feasible[~missing]) and not feasible[ds>4].any()
    flags=dict(coldValley=cold,warmHumid=warm,dry=wet<.34,arid=wet<.16)
    for key,mask in flags.items():
        assert int((mask&land).sum())==pin['conditions'][key]
    assert int(land.sum())==pin['seafloor']['land']
    assert int((dist>4).sum())==pin['wetnessByDistance']['far']['n']
    edges=A(r['baseline']['clipped'])>0
    probes=A(d['samples']).reshape(-1,4)
    unique=(np.diff(np.sort(probes,axis=1),axis=1)!=0).all(1)
    # Mutually exclusive attribution of sample coverage. Wetness can still be low on a hit.
    reasons=dict(local=hit==0,upwind=hit>0,windMiss=missing&feasible,
                 radialMiss=(ds<=4)&~feasible,noNearby=ds>4)
    assert np.all(sum(v.astype(int) for v in reasons.values())==1)
    channels=dict(ocean=ocean,shelf=shelf,invasion=inlet)
    seen={k:(v>0)|(v[probes]>0).any(1) for k,v in channels.items()}
    assert np.array_equal(~missing,seen['ocean']|seen['shelf']|seen['invasion'])
    masks=dict(land=land,**flags,zero=missing,withSource=~missing,
               shadowed=shadow>0,edge=edges,afterFour=long>4,unreached=long<0,
               nearMiss=missing&(ds<=4),windMiss=missing&feasible,farSource=ds>4,
               farWater=dist>4,farWaterHit=(dist>4)&~missing,
               farWaterMiss=(dist>4)&missing,stageFar=distance(~stage)>4,
               initialFar=distance(~prior)>4,initialWater=~prior)
    masks.update({f'distance{step}':dist==step for step in (1,2,3,4)})
    masks.update({f'first{step}':hit==step for step in (1,2,3,4)})
    masks={k:v&land for k,v in masks.items()}
    counts=dict(**reasons,zero=missing,dry=wet<.34,arid=wet<.16,late=long>4,never=long<0,
        clipped=edges,repeated=~unique,shadowed=shadow>0,boosted=boost>0,
        lostDryBoundary=(before>=.34)&(wet<.34),gainedDryBoundary=(before<.34)&(wet>=.34),
        activeHeight=z>.58,overBound=wet>.131,**seen)
    means=dict(source=stock,transport=vapor,latitudeTerm=.12*lat,base=before,
        upwindBarrier=wall,barrier=barrier,shadowLoss=.38*shadow,gain=boost,wet=wet,
        afterFullRay=A(ext['wet']))
    edits={k:A(v['wet'] if k=='extended' else v) for k,v in r['edits'].items()}
    note=dict(seed=seed,sha256=r['sha256'],calls=d['calls'],status=pin['status'],
        maxElevation=float(z[land].max()),maxMountain=float(mountain[land].max()),
        firstToLastLand=int((prior!=stage).sum()),firstToLastWet=int((wet!=d['firstWet']).sum()),
        stageToFinalLand=int((land!=stage).sum()),firstToFinalLand=int((land!=prior).sum()),
        inlandWater=int((ocean==.5).sum()),openWater=int((ocean==1).sum()),
        farExceptions=[])
    for q in np.flatnonzero(masks['farWaterHit']):
        step=int(hit[q])
        i=int(q if not step else probes[q,step-1])
        note['farExceptions'].append(dict(cell=int(q),step=step,donor=i,source=d['source'][i],
            transfer=float(vapor[q]),wet=float(wet[q]),donorLand=bool(land[i])))
    return note,(masks,counts,means,edits)


def combine(rows):
    return tuple({k:np.concatenate([r[j][k] for r in rows]) for k in group}
                 for j,group in enumerate(rows[0]))


def report(seed,groups):
    masks,counts,means,edits=groups
    wet=means['wet']
    for group,mask in masks.items():
        if not mask.any():
            continue
        x=wet[mask]
        row=dict(seed=seed,group=group,n=len(x))
        row.update({k:int(v[mask].sum()) for k,v in counts.items()})
        row.update({k:round(float(v[mask].mean()),9) for k,v in means.items()})
        row.update(maxWet=float(x.max()),maxVapor=float(means['transport'][mask].max()),
                   maxExtended=float(means['afterFullRay'][mask].max()))
        yield 'cohorts',row
        for channel,v in edits.items():
            y=v[mask]
            yield 'interventions',dict(seed=seed,group=group,mode=channel,n=len(x),
                delta=round(float((y-x).mean()),9),higher=int((y>x).sum()),lower=int((y<x).sum()),
                outOfDry=int(((y>=.34)&(x<.34)).sum()),intoDry=int(((y<.34)&(x>=.34)).sum()),
                outOfHumid=int(((y<.52)&(x>=.52)).sum()),intoHumid=int(((y>=.52)&(x<.52)).sum()))


if __name__=='__main__':
    folder=Path(sys.argv[1])
    notes,rows=zip(*(read(p['integrated'],folder) for p in PINS))
    table={'cohorts':[],'interventions':[]}
    for seed,values in zip([d['seed'] for d in notes]+['all'],[*rows,combine(rows)],strict=True):
        for tag,item in report(seed,values):
            table[tag].append(item)
    for name,records in table.items():
        with (folder/(name+'.csv')).open('w',newline='') as stream:
            out=csv.DictWriter(stream,fieldnames=records[0],lineterminator='\n')
            out.writeheader()
            out.writerows(records)
    (folder/'journal.json').write_text(json.dumps(notes,indent=1,allow_nan=False)+'\n')
