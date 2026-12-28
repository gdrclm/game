"""Compare owners at identical material addresses even when the new climate partition splits a band."""
from hashlib import sha256
from pathlib import Path
import numpy as np
import sys
import json
from physical_access import E,states,content,read,unpack,fingerprint,read_access
from simulation import season_signature,SHAPE

PAIRS=((3,0),(4,1),(0,2))
TIMING=('cadence','persistence','recurrence')


def take(b,signature):
    if sha256(b).hexdigest()!=signature:
        raise ValueError('stale packet')
    return json.loads(b)


def expand(idx,key,y):
    idx=np.asarray(idx)
    y=np.asarray(y,dtype=float)
    assert np.array_equal(np.unique(key[key>=0]),idx)
    assert y.shape[0]==len(idx)
    values=np.full((len(key),)+y.shape[1:],np.nan)
    valid=key>=0
    values[valid]=y[np.searchsorted(idx,key[valid])]
    return values


def load(out,row,receipt,scoped,domains,access):
    s=row['seed']
    d=out/row['mode']
    b=d/'bound'
    m=read(d/f'{s}.json')
    cert=receipt['certificate']
    assert m['seed']==s==receipt['seed']==scoped['seed']==domains['seed']
    assert fingerprint(m)==row['origin']==cert['origin']==scoped['origin']==domains['origin']
    assert cert['access']==fingerprint(access)
    wet=read_access(out,row,access)
    obs=unpack(d/f'{s}-observations.npz')
    for j in range(8,12):
        assert m['seasons'][j]['source']==season_signature({k:v[j].reshape(SHAPE) for k,v in obs.items()})
    coord=unpack(b/f'{s}-grid.npz')
    local=unpack(b/f'{s}-local.npz')
    env=take((b/f'{s}-environment.json').read_bytes(),receipt['input'])
    packet=take((b/f'{s}-domains.json').read_bytes(),domains['hash'])
    assert env['coordinates']==content(coord)==receipt['coordinates']
    assert env['local']==content(local)==receipt['local']
    assert env['physical']==packet['origin']==row['origin']
    assert env['certificate']==cert
    assert receipt['input']==domains['input']==packet['input'] and domains['areas']==packet['coverage']
    assert packet['activity']==receipt['support'] and np.array_equal(local['band'],coord['climate'])
    assert s==packet['seed']==env['seed']
    land=coord['body']>=0
    assert np.array_equal(land,coord['drainage']>=0)
    exposure=land&(obs['inundated'][8:]==0).all(0)
    assert np.all(wet['dry'][:,exposure]==m['steps']) and exposure.sum()==scoped['dry']['permanent']
    groups={}
    for name,q in packet['compact'].items():
        assert list(q['cols'])==domains['fields'][name]
        groups[name]={k:expand(q['indices'],coord[q['geometry']],y) for k,y in q['cols'].items()}
    assert len(groups)==7 and sum(map(len,groups.values()))==26
    groups['local']=dict(zip(env['fields'],local['value'].T,strict=True))
    tab={int(v['id'][5:]):v for v in packet['timing']}
    assert len(tab)==len(packet['timing'])
    ids=sorted(tab)
    v=np.full((len(ids),len(TIMING)),np.nan)
    counts=np.bincount(coord['climate'][exposure],minlength=max(ids)+1)
    landCounts=np.bincount(coord['climate'][land],minlength=max(ids)+1)
    for i,k in enumerate(ids):
        x=tab[k]['permanent']
        assert tab[k]['cells']==landCounts[k]
        if x is None:
            assert not landCounts[k]
            continue
        assert x['counts']==[counts[k]]*4
        if not counts[k]:
            assert x['timing'] is None
            continue
        v[i]=x['timing']['scores']
    t=expand(ids,coord['climate'],v)
    assert np.isfinite(t[exposure]).all()
    # Do not project a terrestrial timing observation onto inundated recipients of the same band.
    t[~exposure]=np.nan
    groups['timing']=dict(zip(TIMING,t.T,strict=True))
    for k,g in groups.items():
        for f in g.values():
            assert np.isfinite(f[exposure if k=='timing' else land]).all()
            assert np.nanmin(f)>=0 and np.nanmax(f)<=1.
    rain=obs['precip'][8:].sum(0)
    renewed=wet['newLocal'].sum(0)*90./m['steps']
    return dict(seed=s,origin=row['origin'],sha=domains['hash'],coordinates=coord,land=land,dry=exposure,
                channels=groups,source=cert,rain=rain,renewed=renewed)


def current(out):
    return [load(out,*args) for args in zip(states(),read(E/'environments.json'),
            read(E/'environments-scope.json'),read(E/'environment-domains.json'),
            read(E/'access-2.json')['observed'],strict=True)]


def membership(a,b):
    # Compare full equivalence classes. Equal numeric identifiers do not establish equal support.
    assert a.shape==b.shape and np.array_equal(a>=0,b>=0)
    def sizes(y):
        _,i,c=np.unique(y,return_counts=True,return_inverse=True,axis=0)
        return c[i.ravel()]
    common=sizes(np.column_stack([a,b]))
    return (common!=sizes(a))|(common!=sizes(b))


def delta(a,b,mask):
    assert mask.any() and np.isfinite(a[mask]).all() and np.isfinite(b[mask]).all()
    x=a[mask]
    y=b[mask]
    v=y-x
    k=int(np.abs(v).argmax())
    return dict(count=len(v),changed=int((v!=0).sum()),increase=int((v>0).sum()),initial=float(x.mean()),
                final=float(y.mean()),meanAbs=float(np.abs(v).mean()),maximum=float(np.abs(v[k])),
                at=int(np.flatnonzero(mask)[k]),before=float(x[k]),after=float(y[k]))


def compare(x,y):
    assert x['seed']==y['seed'] and x['origin']!=y['origin']
    for k in ('ground','kinship','stone','W','streams'):
        assert x['source'][k]==y['source'][k]
    land=x['land']
    dry=x['dry']&y['dry']
    sea=~land
    changed={}
    for k in x['coordinates']:
        a,b=[r['coordinates'][k] for r in (x,y)]
        if k in ('rock','sea','body'):
            assert np.array_equal(a,b)
        changed[k]=membership(a,b)
    diff={}
    for name,group in x['channels'].items():
        mask=dry if name=='timing' else land
        diff[name]={k:delta(v,y['channels'][name][k],mask) for k,v in group.items()}
    for k in diff['terrain'].values():
        assert k['changed']==0
    assert diff['food']['foodStress']['changed'] and diff['scarcity']['deficitPersistence']['changed']
    assert diff['timing']['persistence']['changed']
    # Count both local and inherited differences. The partition itself is not a physical variable.
    groups=x['channels'],y['channels']
    def different(name,k):
        return groups[0][name][k]!=groups[1][name][k]
    decomposition={}
    for name in ('climate','season'):
        for k in groups[0][name]:
            raw=different('local',k.replace('Pressure','Signal'))
            observed=different(name,k)
            code=raw.astype(int)+2*changed['climate']+4*observed
            for mask,key in ((land,'land'),(sea,'sea')):
                decomposition.setdefault(key,{})[k]=np.bincount(code[mask],minlength=8).tolist()
    ocean={name:{k:delta(v,groups[1][name][k],sea) for k,v in groups[0][name].items()}
           for name in ('climate','season','food','scarcity')}
    return dict(seed=x['seed'],initial=x['origin'],final=y['origin'],fromHash=x['sha'],toHash=y['sha'],
        source={k:delta(x[k],y[k],land) for k in ('rain','renewed')},land=int(land.sum()),sea=int(sea.sum()),
        changedMembers={k:int(mask.sum()) for k,mask in changed.items()},
        dry=dict(both=int(dry.sum()),lost=int((x['dry']&~y['dry']).sum()),gained=int((y['dry']&~x['dry']).sum())),
        groups=diff,climateMembership=decomposition,marine=ocean)


if __name__=='__main__':
    rows=current(Path(sys.argv[1]))
    report=[compare(rows[a],rows[b]) for a,b in PAIRS]
    print(json.dumps(report,indent=1,allow_nan=False))
