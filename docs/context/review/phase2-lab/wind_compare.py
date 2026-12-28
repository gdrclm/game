"""Use full-sphere innovations, a reusable distribution table and blind years."""
from pathlib import Path
import sys
import json
import numpy as np
from scipy.special import ndtr
from scipy.sparse import csr_matrix
from scipy.spatial import cKDTree
from synoptic_cov import normals,autoregress,centers,kernel
from ledger5 import content
from wind3 import measure
from wind_load import pressures,evaluate,spatial
from wind_law import VERSION,law,draw,decode,read,E
from weather_archive import SITES,source,FEATURE_NAMES,TRAIN,WIDTH,PER,Q


def interpolation(xyz,L):
    # Regular integration points only, with no land mask, observations or site selection.
    grid,area=centers(SITES)
    if (xyz.ndim!=2 or xyz.shape[1]!=3 or not np.isfinite(xyz).all() or
        not np.allclose((xyz**2).sum(1),1.,rtol=0.,atol=2.e-14) or not np.isfinite(L) or L<=0):
        raise ValueError('bad weather context')
    i=cKDTree(xyz)
    j=cKDTree(grid)
    mat=i.sparse_distance_matrix(j,L*np.sqrt(-np.log(np.finfo(float).eps)/2.),output_type='coo_matrix')
    a,b=mat.row,mat.col
    raw=np.exp(-2.*(mat.data/L)**2)*np.sqrt(area[b])
    length=np.sqrt(np.bincount(a,raw**2,minlength=len(xyz)))
    assert np.min(length)>0
    return csr_matrix((raw/length[a],(a,b)),shape=mat.shape)


def latent(seed,year,xyz,L=None):
    k=read(E/'synoptic-cov.json')
    xy=interpolation(xyz,k['scaleChord'] if L is None else L)
    # The independent support and rank source are unchanged if the coast or a route changes.
    noise=normals(seed,year,SITES,Q*PER*WIDTH)
    weights=np.empty((len(xyz),Q*PER*WIDTH))
    for j in range(0,weights.shape[1],64):
        weights[:,j:j+64]=xy@np.ascontiguousarray(noise[:,j:j+64])
    return ndtr(autoregress(weights,k['lags']['1'])).reshape(-1,WIDTH)


def sector(grid,ref,name):
    out={}
    for k,data in grid.items():
        out[k]=dict(duty=data['fraction'],episodes=data['completePerBlock'],peak=data['meanEventPeak'],
                    duration=data['hoursPerComplete'],starts=data['startsPerDay'],count=data['exceedances'],
                    east=data['companion']['east1']['fraction'],north=data['companion']['north1']['fraction'],
                    within=data['timeInside']['fraction'],across=data['timeAcross']['fraction'])
    ref[name]=out


def assess(a,sim,table,ref):
    real=a['speed'].reshape(-1,WIDTH)
    b=a['x'].reshape(-1,len(FEATURE_NAMES))
    d=a['dry']
    mixed=(d>0)&(d<1.)
    sea=d==0.
    ids=SITES[sea]
    coast=np.zeros_like(sea)
    coast[sea]=spatial(d.reshape(128,64),ids)
    full=d==1.
    # Include the extreme latitude bands, the excluded sector and all mixed contacts.
    polar=abs(centers(SITES)[0][:,2])>=np.sin(np.deg2rad(66.56))
    west=SITES//64<96
    masks=dict(sea=sea,time=sea&west,sector=sea&~west,coast=coast,
             mixed=mixed,land=full,landSector=full&~west,mixedSector=mixed&~west,polar=polar&sea)
    assert np.all(sea.astype(int)+mixed+full==1)
    w=np.repeat(a['area'],Q*PER)
    obs,mod=pressures(real),pressures(sim)
    reports={}
    dates=Q*PER
    traces=[('observed',real),('generated',sim)]
    for name,g in masks.items():
        f=np.repeat(g,dates)
        result={key:evaluate(obs[key],mod[key],w,f,ref[key]) for key in ref}
        if name in ('time','sector','land','mixed','polar','coast'):
            for tag,v in traces:
                measured=measure(v.reshape(len(d),-1)[g],SITES[g],np.ones((int(g.sum()),dates),bool))
                sector(measured,result,tag)
        reports[name]=result
    outside=((b<table['low'])|(b>table['high'])).any(1)
    reports['outside']={key:evaluate(obs[key],mod[key],w,outside,ref[key]) for key in ref}
    return reports


def interventions(table,x,rank):
    flat=decode(table,x)
    v=draw(table,flat,rank)
    assert np.array_equal(draw(table,decode(table,x[::-1]),rank[::-1]),v[::-1])
    affected={}
    # Change one measured circumstance at a time; the state of some paired inputs
    # will be thermodynamically implausible. This audits the conditional function only.
    for j,name in enumerate(FEATURE_NAMES):
        a=x.copy()
        idx=np.roll(np.arange(len(x)),len(x)//2)
        if j==5:
            a[:,5:7]=x[idx,5:7]
            name='season'
        elif j==6:
            continue
        else:
            a[:,j]=x[idx,j]
        w=draw(table,decode(table,a),rank)
        diff=(w!=v).any(1)
        same=(x==a).all(1)
        assert not (same&diff).any()
        affected[name]=dict(changed=int((~same).sum()),response=int(diff.sum()),
            meanDelta=float(np.abs(pressures(w)['peak']-pressures(v)['peak']).mean()))
    assert np.array_equal(draw(table,decode(table,x),rank),v)
    return dict(n=len(x),restored=True,probes=affected)


def trial(root,table,year):
    if year in TRAIN:
        raise ValueError('not held out')
    a=source(root,year)
    seed=read(E/'wind3.json')['seed']
    xyz,w=centers(SITES)
    u=latent(seed,year,xyz)
    x=a['x'].reshape(-1,len(FEATURE_NAMES))
    ids=decode(table,x)
    v=draw(table,ids,u)
    # W3 reference seed, full independent driving field across ocean and land.
    probes=interventions(table,x[::79],u[::79])
    ref=read(E/'wind-load.json')['unc']
    result=assess(a,v,table,ref)
    return dict(year=year,hash=content(a),version=VERSION,law=content(table),
                slots=WIDTH*len(x),wind=content(dict(wind=v)),ranks=content(dict(ranks=u)),
                seed=seed,used=len(np.unique(ids)),intervention=probes,measures=result)


if __name__=='__main__':
    root=Path(sys.argv[1])
    h=law(root)
    results=[]
    for year in map(int,sys.argv[2:]):
        value=trial(root,h,year)
        print(year,value['wind'],file=sys.stderr,flush=True)
        results.append(value)
    print(json.dumps(results,indent=1,allow_nan=False))
