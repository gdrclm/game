"""Assess transport of the conditional *mean* under world-specific group frequencies, without prediction substitution."""
from pathlib import Path
import numpy as np
import json
import sys
from ground import E,read
from physical_access import states,content,unpack,fingerprint,bind,Planet
from wind_coverage import TRANSFER,VERSION
from wind_native import moments,law
from background import opened


def proof(out):
    table=law(out)
    m,_=moments(out,table)
    h=read(E/'wind-coverage.json')
    holds=unpack(out/'wind-2015.npz')
    r=unpack(out/'wind-removed.npz')
    if not (h['year']==TRANSFER and h['version']==VERSION and content(holds)==h['holdout']['payload']
            and content(r)==h['omit'] and content(m)==h['moments'] and content(table)==h['table']):
        raise ValueError('incompatible independent observation')
    assert np.array_equal(holds['pred'],m['peak'][holds['i']])
    return m,r,holds


def compare(h,r,pop,kind,mean):
    # Reweight the independent archive by actual model usage. No unobserved values
    # are filled. Preserve the missing share of the target distribution.
    count=len(pop)
    assert np.isfinite(pop).all() and pop.min()>=0 and pop.sum()>0
    a=pop/pop.sum()
    def reference(select):
        ids=h['i'][select]
        w=h['weights'][select]
        actual=h['actual'][select]
        def accumulate(v):
            return np.bincount(ids,weights=w*v,minlength=count)
        mass=accumulate(np.ones_like(w))
        known=mass>0
        cond=accumulate(actual)/np.where(known,mass,1.)
        w0=a[known].sum()
        if w0==0:
            return dict(missing=1.,used=0,comparison=None)
        world=a[known]/w0
        target=world@cond[known]
        predicted=world@mean[known]
        error=cond[known]-mean[known]
        block=accumulate((actual-h['pred'][select])**2)/np.where(known,mass,1.)
        return dict(missing=float(a[~known].sum()),used=int(np.count_nonzero(a*known)),
            missingGroups=np.flatnonzero((a>0)&~known).tolist(),
            comparison=dict(archive=float(target),estimate=float(predicted),bias=float(predicted-target),
            groupRMSE=float(np.sqrt(world@(error**2))),blockRMSE=float(np.sqrt(world@block[known])),
            mae=float(world@abs(error))))
    def variation(limits):
        ok=np.isfinite(limits)
        d=limits[ok]-mean[ok]
        v=a[ok]
        if v.sum()==0:
            return dict(missing=1.)
        return dict(missing=float(a[~ok].sum()),original=float(v@mean[ok]/v.sum()),
                change=float(v@d/v.sum()),meanAbsolute=float(v@abs(d)/v.sum()),
                worst=float(abs(d[v>0]).max()))
    return dict(blocks=float(pop.sum()),groups=int((a>0).sum()),predicted=float(a@mean),
        source=reference(h['kind']==kind),allSurfaces=reference(np.ones(len(h['i']),bool)),
        sector=reference(h['sector']) if kind==0 else None,
        sensitivity={k:variation(v) for k,v in r.items()})


def trial(out,p,inputs,row,receipt):
    m,r,h=inputs
    s=row['seed']
    a,x,_,_,clock,_,_=bind(p,out,row)
    observed=unpack(out/row['mode']/f'{s}-wind-load.npz')
    if not (content(observed)==receipt['load'] and receipt['origin']==row['origin']==fingerprint(a)
        and receipt['calendar']==a['mode'] and receipt['seed']==s and receipt['mechanical']==content(m)):
        raise ValueError('incompatible wind receipt')
    i=observed['leaf']
    assert np.array_equal(observed['peak'],m['peak'][i])
    wet=opened(clock['tick'],row['steps']).transpose(2,0,1)/row['steps']
    sea=x['z']<=0
    dry=~sea
    shore=sea&dry[p.neighbors].any(1)
    bank=dry&sea[p.neighbors].any(1)
    North=sea&(p.lat>0)&observed['outside'].any((1,2))
    South=sea&(p.lat<0)&observed['outside'].any((1,2))
    assert not wet[dry].any()
    def domain(mask,weights=None):
        assert mask.any() and (sea[mask].all() or dry[mask].all())
        ids=i[mask]
        w=weights[mask] if weights is not None else np.ones(ids.shape)
        freq=np.bincount(ids.ravel(),weights=w.ravel(),minlength=len(m['peak']))
        measures=compare(h,r,freq,int(dry[mask].all()),m['peak'])
        measures.update(cells=int(mask.sum()),matchedOff=float(np.average(observed['offLeaf'][mask],weights=w)),
                     missing=int((observed['missing'][mask]&(w>0)).sum()),
                     outside=int((observed['outside'][mask]&(w>0)).sum()))
        return measures
    return dict(seed=s,origin=row['origin'],calendar=row['mode'],wind=receipt['load'],
        full=domain(sea),exposed=domain(sea,wet),waterEdge=domain(shore),exposedEdge=domain(shore,wet),
        bank=domain(bank),allDry=domain(dry),north=domain(North),south=domain(South))


def study(out,records,styles):
    p=Planet()
    control=proof(out)
    b=[]
    for i in [0,1]:
        a=styles[i]
        before=trial(out,p,control,states()[i],a['base'])
        after=trial(out,p,control,records[i],a['arms'][0])
        b.append(dict(before=before,after=after))
        print(before['seed'],[round(r['exposed']['source']['comparison']['bias'],5) for r in (before,after)],file=sys.stderr)
    return b


if __name__=='__main__':
    out=Path(sys.argv[1])
    payload=[read(Path(f)) for f in sys.argv[2:]] or [read(E/name) for name in ('marine-column.json','marine-effect.json')]
    print(json.dumps(study(out,*payload),indent=1,allow_nan=False))
