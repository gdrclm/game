"""Check the JS laboratory response from raw gridded observations and a second reduction."""
from pathlib import Path
import sys
import json
from hashlib import sha256
import numpy as np
from lab5 import VERSION
from ledger5 import content
from proof4 import fingerprint,read,unpack
from simulation import DAY,N

NAMES=('waterReliabilityInverse','waterStress','droughtPressure','floodInstability')


def equal(x,y):
    if np.shape(x)!=np.shape(y) or not np.allclose(x,y,rtol=3e-12,atol=2e-13,equal_nan=False):
        raise ValueError('incompatible reduction')


def check_links(rows,targets,coord,mask,inv):
    # Rebuild the union of real addresses for each basin. A foreign but resolvable key is still wrong.
    if not np.array_equal(coord['sea']<0,mask):
        raise ValueError('incompatible shoreline')
    refs=[(set(),set()) for _ in rows]
    for i,rock,sky in zip(inv,coord['rock'][mask],coord['climate'][mask],strict=True):
        refs[i][0].add(f'relief_{rock}')
        refs[i][1].add(f'band_{sky}')
    for row,t,(rock,sky) in zip(rows,targets,refs,strict=True):
        if not (set(row['reliefRegionIds'])==rock and set(row['climateBandIds'])==sky):
            raise ValueError('wrong footprint')
        expected=[] if mask[t] else [f'sea_{coord["sea"][t]}']
        if expected!=row['terminalSeaRegionIds']:
            raise ValueError('wrong sea')


def compare(q,seed):
    home=q/'projection'/'cosine-1'
    def at(prefix,suffix):
        return q/prefix/'cosine-1'/f'{seed}{suffix}'
    manifest=read(q/'cosine-1'/f'{seed}.json')
    terrain=unpack(q/'cosine-1'/f'{seed}-terrain.npz')
    out=unpack(q/'cosine-1'/f'{seed}-observations.npz')
    access=unpack(at('access','.npz'))
    fields=unpack(at('local','.npz'))
    coords=unpack(home/f'{seed}-addresses.npz')
    src=home/f'{seed}-input.json'
    d=read(src)
    e=read(home/f'{seed}-result.json')
    r=e['report']
    assert read(home/f'{seed}.json')==r and d['seed']==r['seed']==manifest['seed']==seed
    assert r['version']==d['version']==VERSION and r['physical']==d['physical']==fingerprint(manifest)
    assert r['input']==sha256(src.read_bytes()).hexdigest()
    assert d['coordinates']==content(coords) and d['local']==content(fields)
    assert d['certificate']==read(q/'cross'/f'{seed}.json')[0]
    assert fingerprint(read(at('access','.json')))==d['certificate']['access']
    assert read(at('access','.json'))['fields']==content(access)
    assert np.array_equal(fields['band'],coords['climate'])
    assert len(d['regions'])==len(fields['anchors'])
    assert np.array_equal([v['mean'] for v in d['regions']],fields['mean'])
    assert np.array_equal([v['count'] for v in d['regions']],fields['areaCells'])
    assert list(map(lambda v:v['id'],d['regions']))==['band_'+str(a) for a in fields['anchors']]
    assert r['water']['sourceFieldsIgnored'] and not r['gate']['intake'] and not r['gate']['macro']
    assert r['gate']['failure'] and len(r['publicFields'])==11
    dry=terrain['z']>0
    assert np.array_equal(dry,coords['drainage']>=0)
    labels,inv,count=np.unique(coords['drainage'][dry],return_counts=True,return_inverse=True)
    wt=d['water']
    responses=e['profiles']['measuredWater']
    rows=d['groups']['riverBasins']
    assert len(labels)==len(wt)==len(rows)==len(responses)
    for i,k in enumerate(labels):
        assert int(k)<N and wt[i]['id']==responses[i]['id']==rows[i]['riverBasinId']=='drain_'+str(k)
    targets=np.array([v['outlet'] for v in wt])
    assert np.array_equal(terrain['basins'][dry],targets[inv])
    assert np.array_equal(count,[v['cells'] for v in wt])
    check_links(rows,targets,coords,dry,inv)
    for k,j in (('terminalSeaRegionIds','wrong sea'),('reliefRegionIds','wrong footprint'),
                ('climateBandIds','wrong footprint')):
        different=next(v[k] for v in rows if set(v[k])!=set(rows[0][k]))
        bad=[dict(rows[0],**{k:different})]+rows[1:]
        try:
            check_links(bad,targets,coords,dry,inv)
        except ValueError as ex:
            assert str(ex)==j
        else:
            raise AssertionError('foreign but well-formed link')
    def test(src,val):
        equal(np.array([v[src] for v in wt]),val)
    def reduce(x):
        return np.bincount(inv,weights=x[dry],minlength=len(labels))
    def total(k):
        return np.add.reduce(out[k][-4:],axis=0)
    def duration(k):
        return np.add.reduce(access[k],axis=0)
    area=manifest['area']
    steps=manifest['steps']*4
    dt=360*DAY/steps
    land=duration('dry')
    f=(steps-land)/steps
    never=~np.logical_or.reduce(out['inundated'][-4:],axis=0)
    assert np.all((land[dry]==steps)|~never[dry])
    test('areaM2',area*count)
    test('permanentLand',reduce(never))
    test('wetMean',reduce(f)/count)
    test('varyingLakeCells',reduce((land>0)&(land<steps)))
    variance=reduce(f*(1.-f))*4/count
    test('lakeVariation',variance)
    for key,j in [('dry','dryCell'),('movement','flow'),('direct','bank'),('local','local'),('network','reachable')]:
        test(j+'Seconds',dt*reduce(duration(key)))
    d=reduce(land)
    test('footprintM2S',dt*area*d)
    km=access['networkKm']
    n=access['network']
    assert np.array_equal(np.isfinite(km),n>0)
    distance=reduce((np.where(n>0,km,0.)*n).sum(0))
    reach=reduce(duration('network'))
    equal(np.array([r['meanReachKm'] for r in wt if r['meanReachKm'] is not None]),distance[reach>0]/reach[reach>0])
    assert np.array_equal([r['meanReachKm'] is None for r in wt],reach==0)
    shortage=np.maximum(0,total('airDeficit')-(total('rain')+total('melt')))
    rain=total('rain')*never
    thaw=total('melt')*never
    query=total('airDeficit')
    mouth=(terrain['down']>=0)&~dry[terrain['down']]
    for key,x in [('exchanged',total('evap')),('opportunity',query),('coldEnd',out['snow'][-1]),
            ('exposedRain',rain),('exposedThaw',thaw),('exposedOpportunity',query*never),
            ('shortfall',shortage*never),('outlet',total('terminal')),
            ('outletWarm',duration('warmDryKgM2')*mouth),('renewalWarm',duration('supportedKgM2')*mouth)]:
        test(key+'Kg',reduce(x)*area)
    basins=np.array([b['basinType'] for b in rows])
    cont=np.array([b['basinContinuity'] for b in rows])
    fragile=(basins=='endorheic')|(cont<.45)
    stable=(basins=='exorheic')&(cont>.62)
    policy=r['water']['policy']
    result={}
    for i,(den,num,threshold,name) in enumerate(zip(
            (d,reduce(query),reduce(query*never),np.ones(len(rows))),
            (reduce(duration('local')),reduce(total('evap')),reduce(shortage*never),variance),
            ('reliability','stress','drought','flood'),NAMES,strict=True)):
        valid=den>0
        raw=num[valid]/den[valid]
        if i<2:
            raw=1.-raw
        for key in ['raw','observed']:
            assert np.array_equal([b[key][name] is not None for b in responses],valid)
        equal(np.array([b['raw'][name] for b in responses if b['raw'][name] is not None]),raw)
        threshold=policy[threshold+'Threshold']
        power=np.where(stable,policy['stableExponent'],policy['contrastExponent']) if i==3 else np.where(
            fragile,policy['brittleExponent'],policy['contrastExponent' if i else 'stableExponent'])
        t=np.maximum((raw-threshold)/(1.-threshold),0.)
        centered=np.minimum(t,1.-t)*2
        y=np.maximum(0.,centered)**power[valid]*.5
        pred=np.where(t>.5,1-y,y)
        measured=np.array([b['observed'][name] for b in responses if b['observed'][name] is not None])
        err=float(np.max(abs(measured-pred),initial=0))
        assert err<=5.00001e-7
        old=np.array([b[name] for b in e['profiles']['water']])[valid]
        report=r['water']['fields'][name]
        assert int(valid.sum())==report['observed'] and int((old!=measured).sum())==report['changed']
        result[name]=dict(**report,maxRoundError=err)
    return dict(seed=seed,physical=r['physical'],input=r['input'],coordinates=r['coordinates'],local=r['local'],
                profiles=r['profiles'],groups=r['groups'],references=r['refs'],records=len(rows),
                land=int(dry.sum()),registered=r['publicFields'],water=result,climate=r['climate'],
                rejected={k:v['rejected'] for k,v in r['counts'].items() if v['rejected']},
                intake=r['gate']['byCode'],first=r['gate']['failure']['message'])


if __name__=='__main__':
    root=Path(sys.argv[1])
    print(json.dumps([compare(root,int(s)) for s in sys.argv[2:]],allow_nan=False,indent=1))
