"""Validate the layered inventories, replay and the matched, immutable L baseline."""
import sys,json
import numpy as np
from pathlib import Path
from pin import BASE,PAIRS
from publish import round_endpoint
from worlds_lab import sha,wire


def read(p):
    return json.loads(p.read_bytes())


def check(t,i):
    seed=str(PAIRS[i]['integrated']['seed'])
    previous=read(BASE/'evidence/wall'/f'{seed}.json')
    out=dict(seed=int(seed))
    for mode in ('wall','half','seam','repeat')+(('fast','slow') if not i else ()):
        d=t/(mode+'-v')
        r=read(d/(seed+'.json'))
        ref=previous if mode!='seam' else read(BASE/'evidence/seam'/(seed+'.json'))
        assert r['carrier']==ref['meta'] and r['source']==ref['info']
        assert r['steps']==ref['steps']*(2 if mode=='half' else 1)
        assert len(r['trace'])==12
        if mode=='wall':
            main=r
        elif mode=='repeat':
            assert r==main
            continue
        history=r['trace']
        assert all(x['end']==y['start'] for x,y in zip(history,history[1:]))
        assert all(all(np.isfinite(v) and v>=0 for v in x['stocks'].values()) for x in history)
        assert all(abs(sum(x['stocks'].values())-ref['info']['kgPerM2'])<1e-8 for x in history)
        for x in history:
            assert max(abs(x['residual']),x['worst'])<1e-9 and abs(x['airWaterError'])<1e-8
        out[mode]=dict(peak=r['stats']['peak'],mean=r['stats']['mean'],top328=r['stats']['top328'],
            areaAbove2km=sum(x['share'] for x in r['altitude'][2:]),
            annualSnow=[x['stocks']['snow'] for x in history[3::4]],
            year3Film=[x['endFilm'] for x in history[-4:]],year3Open=[x['endOpen'] for x in history[-4:]],
            maxWaterError=max(abs(x['residual']) for x in history),
            maxVaporError=max(abs(x['airWaterError']) for x in history),
            relativeD=r['relativeToBaseline'],relativeControl=r.get('relativeToWall'),
            leeMean=r.get('leeMean'),steps=r['steps'])
    for suffix in ('.json','-pin.json'):
        assert (t/'published'/(seed+suffix)).read_bytes()==(t/'published2'/(seed+suffix)).read_bytes()
    with np.load(t/'repeat-v'/(seed+'.npz')) as a,np.load(t/'wall-v'/(seed+'.npz')) as b:
        assert a.files==b.files and all(np.array_equal(a[k],b[k]) for k in a)
        assert np.allclose(a['rain']+a['snowfall'],a['precip'])
    raw=(t/'obs'/(seed+'.json')).read_bytes()
    assert raw==(t/'obs2'/(seed+'.json')).read_bytes()
    assert sha(raw)==main['checkpoint']['sha256']
    old=json.loads(raw)
    out['oneUlp']=round_endpoint(old)
    assert wire(old)==(t/'published'/(seed+'.json')).read_bytes()
    out['checkpoint']=read(t/'published'/(seed+'-pin.json'))
    return out


if __name__=='__main__':
    print(json.dumps([check(Path(sys.argv[1]),i) for i in range(4)],allow_nan=False,indent=1))
