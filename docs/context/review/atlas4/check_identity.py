"""Counterfactuals for island descent, topographic descent and measured load."""
import json
import sys
from pathlib import Path
import numpy as np

from settings import HERE, ROOTS, VERSION
from seeds import inputs, birth
from sphere import Planet, N
from pin import KM
from crust import form
from geology import BETA
from geography import continents
from identity import controls as old_controls
from kinship import submarine, support, mountain_systems


def synthetic(p):
    old_controls(p)
    # A formerly submerged coherent sill between distant tips. Neither
    # distance nor their shapes enter the credibility test.
    start=256*64+21
    def example(span=12, cause=True, broken=False, foreign=False, bypass=False, spill=False):
        z=np.full(N,-.2)
        root=np.arange(N)
        cells=start+np.arange(span+1)
        root[cells]=start
        z[cells]=-.01
        z[cells[[0,-1]]]=.04
        saddle=cells[span//2]
        z[saddle]=-.025
        u=np.zeros(N)
        if cause:
            u[saddle]=-.02*(1-BETA)
        if broken:
            root[saddle]=saddle
        if foreign:
            root[cells[-1]]=cells[-1]
        if bypass:
            root[cells+256]=start
            z[cells+256]=-.006
        if spill:
            z[cells[1]+256]=-.001
        _,land,area=continents(z,np.zeros(N),p.i,p.j)
        anchors=np.full(N,N)
        np.minimum.at(anchors,land[z>0],np.flatnonzero(z>0))
        x=dict(z=z,roots=root,major=root.copy(),share=np.ones(N),uplift=u,quiet=np.minimum(z,-.001))
        return submarine(p,x,land,area,anchors)
    for n in (2,12,50):
        hits,*_=example(n)
        assert len(hits)==1 and hits[0]['localMerger'] and hits[0]['formerWater']
        assert np.isclose(hits[0]['freeDeltaKm'],(.020 if n==2 else .015)*(1-BETA)*KM)
    assert not example(cause=False)[0] and not example(broken=True)[0]
    assert not example(span=2,foreign=True)[0] and not example(bypass=True)[0]
    assert not example(spill=True)[0][0]['localMerger']
    assert example()==example()
    # Synthetic ridge on a real interior face, held surroundings.
    z=np.zeros(N)
    z[start:start+2]=[.03,.02]
    contact=np.flatnonzero((p.i==start)&(p.j==start+1))[0]
    owner=np.zeros(N,dtype=int)
    owner[start+1]=1
    gap=np.zeros(len(p.i))
    gap[contact]=-1.
    x=dict(z=z,owners=owner,uplift=z.copy(),noCompression=z*0,moved=z,quiet=z*0)
    assert len(mountain_systems(p,x,gap))==1
    assert not mountain_systems(p,x,-gap)
    assert not mountain_systems(p,{**x,'noCompression':z},gap)
    assert not mountain_systems(p,{**x,'uplift':z*0},gap)
    return dict(localSill=True,remoteSill=True,noForcingRejected=True,brokenBridgeRejected=True,
                neighborRejected=True,bypassRejected=True,foreignSpillDetected=True,
                openingNotRange=True,preexistingPeakRejected=True,restored=True)


def inspect(p,d,seed):
    r=inputs(seed)
    origin=birth(p,d,seed)
    state=form(p,r,origin)
    record=support(p,state)
    x=state.fields
    for hit in record['B']:
        for k in hit['gate']:
            at = ((p.i==k)|(p.j==k))&(state.contact['gap']>1e-12)
            assert np.any(at) and x['strain'][k]<0
    assert not mountain_systems(p,x,state.contact['gap']*0)
    assert not mountain_systems(p,{**x,'noCompression':x['z']},state.contact['gap'])
    assert not support(p,form(p,r,origin,mode='rigid'))['B']
    profiles = []
    for steps in (2,4):
        other = form(p,r,origin,steps=steps)
        t = support(p,other)
        profiles.append(dict(steps=steps,A=[a['id'] for a in t['A']],
            B=[b['id'] for b in t['B'] if b['localMerger']],mountains=len(t['mountains']),
            islands=len(t['islands']),flips=int(((x['z']>0)!=(other.fields['z']>0)).sum())))
    if seed==ROOTS[1]:
        assert [(a['root'],a['ancestor']) for a in record['A']]==[(20995,14904),(20995,17144)]
        assert all(r['rigidAlsoWet'] and not r['distinguished'] for r in record['A'])
        assert any(row['root']==20995 for row in record['largeWithoutSaddle'])
    assert support(p,state)==record
    record['sensitivity']=profiles
    return record


if __name__=='__main__':
    p=Planet()
    d,out=map(Path,sys.argv[1:3])
    out.mkdir(exist_ok=True,parents=True)
    records=dict(version=VERSION,controls=synthetic(p),worlds=[])
    for seed in ROOTS:
        record=inspect(p,d,seed)
        (out/f'{seed}-identity.json').write_text(json.dumps(record,indent=1,allow_nan=False)+'\n')
        rows=record['islands']
        row=dict(seed=seed,islands=len(rows),atLeastSeven=sum(t['cells']>=7 for t in rows),
                 supported=sum(r['supported'] for r in record['continents']),
                 A=len(record['A']),rigidOnly=sum(not a['distinguished'] for a in record['A']),
                 B=len(record['B']),localB=sum(b['localMerger'] for b in record['B']),
                 localLargeB=sum(b['localMerger'] and b['largeParents'] for b in record['B']),
                 ranges=len(record['mountains']),sensitivity=record['sensitivity'])
        records['worlds'].append(row)
        print(row,file=sys.stderr,flush=True)
    print(json.dumps(records,indent=1,allow_nan=False))
