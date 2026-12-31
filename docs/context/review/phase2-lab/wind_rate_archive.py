"""Evaluate the frozen law against existing public archives. No refit or draws."""
from pathlib import Path
import numpy as np
import sys,json
from weather_archive import source, SITES, TRAIN, SURFACE_CHECK, E, read
from spell_events import spatial, centers
from wind_rates import evaluate, get, LEVELS, YEAR, WIDTH, ANNUAL, content, VERSION, check


def actual(y, outside, level):
    v = y.reshape(-1, YEAR) >= level
    start = v[:, 1:] & ~v[:, :-1]
    end = ~v[:, 1:] & v[:, :-1]
    other = v[:, 1:] & v[:, :-1]
    within = v.reshape(len(v), ANNUAL, WIDTH)
    inside = (within[:, :, 1:] & ~within[:, :, :-1]).sum(2)
    joins = start[:, WIDTH-1::WIDTH]
    assert joins.shape == (len(y), ANNUAL-1)
    assert np.array_equal(start.sum(1), inside.sum(1)+joins.sum(1))
    assert np.array_equal(start.sum(1)+v[:,0], end.sum(1)+v[:,-1])
    use = ~outside
    reliable = (inside*use).sum(1)+(joins & use[:,1:] & use[:,:-1]).sum(1)
    return dict(starts=start.sum(1), joins=joins.sum(1), inside=inside.sum(1), hours=6*v.sum(1),
                supportedStarts=reliable, supportedHours=6*(within.sum(2)*use).sum(1),
                continued=other.sum(1), first=v[:, 0], last=v[:, -1])


def summarize(weights, observed, expected, other, mask):
    w = weights[mask]
    assert len(w) and (w > 0).all()
    def mean(a):
        return float(np.average(a[mask], weights=w))
    def report(key):
        a,b,c = (t[key] for t in (observed, expected, other))
        return dict(observed=mean(a),conditional=mean(b),independent=mean(c),
                    absError=mean(abs(a-b)),independentAbsError=mean(abs(a-c)))
    zero = expected['hours'] == 0
    none = observed['hours'] == 0
    return dict(cells=len(w), coverage=mean(expected['supportSteps'])/(YEAR-1),
        withoutMass=int((mask&zero).sum()), observedWithoutMass=int((mask&zero&~none).sum()),
        supportedButSilent=int((mask&~zero&none).sum()),
        metrics={k:report(k) for k in ('hours','starts','inside','joins','continued','supportedStarts','supportedHours')})


def audit(root,table,ref):
    year=ref['year']
    assert year not in TRAIN
    a=source(root,year)
    assert content(a)==ref['source'] and content(table)==ref['law']
    d=a['dry']
    coast=np.zeros_like(d,dtype=bool)
    wet=d==0.
    coast[wet]=spatial(d.reshape(128,64),SITES[wet])
    pole=abs(centers(SITES)[0][:,2])>=np.sin(np.deg2rad(66.56))
    sector=SITES//64>=96
    masks=dict(water=wet,unseen=sector&wet,coast=coast,polar=wet&pole,mixed=(d>0)&(d<1.),land=d==1.,
               unseenLand=sector&(d==1.),unseenCoast=sector&coast,unseenMixed=sector&(d>0)&(d<1.))
    x=a['x'].reshape(len(d), ANNUAL,-1)
    levels={}
    for j,k in enumerate(LEVELS):
        conditional,other,gaps=evaluate(table,x,k)
        obs=actual(a['speed'],gaps,k)
        # Compare order-independent addresses and the pre-existing continuous-year observation.
        reverse=evaluate(table,x[::-173],k)
        for group,back in zip((conditional,other),reverse[:2],strict=True):
            for field,value in group.items():
                assert np.array_equal(value[::-173],back[field])
        assert np.array_equal(reverse[-1],gaps[::-173])
        data={name:summarize(a['area'],obs,conditional,other,mask) for name,mask in masks.items()}
        for z,rows in ref['arms']['observed'].items():
            if z not in data:
                continue
            assert rows[j]['cells']==data[z]['cells']
            result=data[z]['metrics']
            np.testing.assert_allclose(result['starts']['observed'],rows[j]['starts'],atol=2.e-12,rtol=0.)
            np.testing.assert_allclose(result['hours']['observed']/(6*YEAR),rows[j]['duty'],atol=1.e-14,rtol=0.)
        levels[str(k)]=data
        print(year,k,[(z,*(round(data[z]['metrics']['starts'][q],4) for q in
                ('observed','conditional','independent')))for z in ('water','unseen','coast','land')],file=sys.stderr,flush=True)
    return dict(year=year,source=ref['source'],levels=levels)


def run(root):
    t=get(root)
    rows=read(E/'surface-independent.json')+read(E/'surface-events.json')
    assert [r['year']for r in rows]==[SURFACE_CHECK,2017,2015,2018,2021]
    return dict(version=VERSION,checks=check(t),years=[audit(root,t,r)for r in rows])


if __name__=='__main__':
    print(json.dumps(run(Path(sys.argv[1])),indent=1,allow_nan=False))
