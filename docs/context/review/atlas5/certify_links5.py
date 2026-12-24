"""Authenticate saved data across water, coastal, scheduling and alternative-path consumers."""
from pathlib import Path
import json
import sys
import numpy as np
from lab5 import VERSION
from certified5 import frozen
from replay5 import receipt
from simulation import Planet
from ledger5 import content
from proof4 import fingerprint,read,unpack
from tiles import surface
from network5 import endpoint_coverage
from exposure5 import TimeSupport,unroll,pack
from links5 import windows
from sailing5 import node_tokens,sampled
from witness5 import Support
from search4 import check_length


def load_bound(base,seed,tag,expected):
    value=read(base/f'{seed}-{tag}.json')
    if fingerprint(value)!=expected:
        raise ValueError('unbound '+tag)
    return value


def schedule(series):
    active=np.zeros(series['extent'],bool)
    for i,j in series['intervals']:
        if not 0<=i<j<=len(active):
            raise ValueError('invalid time interval')
        active[i:j]=True
    if not all(series[k]==v for k,v in windows(active).items()):
        raise ValueError('duplicated, touching or split intervals')
    return active


def verify(p,q,record,repeat):
    ident=record['id']
    s,mode=record['seed'],record['mode']
    m,x,o,w,bits=frozen(p,q,record,clock=True)
    t=surface(p,x,o)
    cover=endpoint_coverage(p,t,o,w)
    roads=q/'network'/mode
    archive=q/'sailing'/mode
    off=q/'witness'/mode
    source=read(roads/f'{s}-summary.json')
    cuts=load_bound(roads,s,'cuts',source['inventory'])
    shores=read(archive/f'{s}.json')
    alternatives=read(off/f'{s}.json')
    fresh=read(q/'access'/mode/f'{s}.json')
    if not (source['physical']==cuts['identity']==shores['physical']==alternatives['physical']==fresh['source']==ident
            and cuts['coverage']==cover and fingerprint(source)==shores['network'] and
            fingerprint(shores)==alternatives['time'] and fresh['clock']==shores['clock'] and
            all(r['seed']==s for r in (source,cuts,shores,alternatives,fresh))):
        raise ValueError('stale projection')
    fields=unpack(q/'access'/mode/f'{s}.npz')
    if content(fields)!=fresh['fields']:
        raise ValueError('access hash')
    kin=load_bound(roads,s,'identity',cuts['certificate'])
    assert kin['z']==m['support'] and kin['source']==m['geology']['source']
    path=(q/'repeat' if repeat else q)/mode/str(s)
    cert,observed=receipt(path,m,o,w,pinned=fresh['clock'])
    timing=TimeSupport(t,m,o,w,bits,observed)
    assert timing.coasts()==shores['contacts']
    results={}
    for name in ('linked','expanded'):
        details=load_bound(archive,s,name,shores[name]['evidence'])
        entry=load_bound(roads,s,name,source[name]['evidence'])
        extra=load_bound(off,s,name,alternatives[name]['details'])
        choices=unpack(off/f'{s}-{name}.npz')
        assert content(choices)==alternatives[name]['paths']
        src=entry['input']
        idx=node_tokens(t,src)
        hubs=t.address([idx[h] for h in src['endpoints']])
        ports=np.array([v['port'] for v in src['ports']],int)
        fixed=Support(p,t,ports,hubs)
        free=Support(p,t,None,hubs)
        matrix=unpack(archive/f'{s}-{name}.npz')['network']
        edge={k:pack(schedule(dict(v['dates'],extent=timing.count))) for k,v in details['edges'].items()}
        surveyed=sampled(src,edge)
        assert content(dict(all=matrix,reduced=surveyed))==shores[name]['net']
        by_id={x['id']:x for x in extra}
        examined=set()
        total=0
        separated=0
        covered=0
        for route,recorded in zip(entry['owner']['candidateRoutes'],details['pairs'],strict=True):
            rid=route['routeId']
            assert rid==recorded['id']
            a,b=(src['endpoints'].index(route[k]) for k in ('fromEndpointId','toEndpointId'))
            missing=(matrix[:,a,b]>0)&~unroll(surveyed[a,b],timing.count)
            assert missing.sum()==recorded['missedBySurvey'] and missing.any()==(rid in by_id)
            total+=int(missing.sum())
            if not missing.any():
                continue
            row=by_id.pop(rid)
            assert row['first']==idx[route['fromEndpointId']] and row['last']==idx[route['toEndpointId']]
            for branch in row['alternatives']:
                key=branch['name']
                assert key not in examined
                examined.add(key)
                scope=free if key.startswith('all_') else fixed
                token=choices[key]
                assert content(dict(tokens=token))==branch['addresses']
                path=t.address(token)
                assert path[0]==hubs[a] and path[-1]==hubs[b]
                step=schedule(dict(branch['served'],extent=timing.count))
                assert np.all(~step|missing)
                # Independent check on all original addresses, no packed intersection shortcut.
                active=timing.active[step].all(0)
                check_length(t,scope.movement,path,branch['lengthKm'],~active)
                assert timing.observe(timing.path(path))==branch['possible']
                crossed=np.flatnonzero(np.diff(t.z[path]>0))
                assert np.stack([token[crossed],token[crossed+1]],axis=1).tolist()==branch['landings']
                covered+=int(step.sum())
                separated+=int(scope is free)*int(step.sum())
                missing&=~step
            assert not missing.any()
        assert not by_id and set(choices)==examined
        assert covered==total==alternatives[name]['covered']==shores[name]['missedBySurvey']
        assert separated==alternatives[name]['otherCoasts']
        results[name]=dict(routes=len(details['pairs']),additional=len(examined),recovered=covered,
                 changedCoast=separated,conditionalScore=source[name]['score']['rawScore'])
    return dict(seed=s,origin=ident,ledger=fingerprint(cert),access=fingerprint(fresh),survey=fingerprint(source),
            times=fingerprint(shores),alternative=fingerprint(alternatives),scope=results)


if __name__=='__main__':
    q=Path(sys.argv[1])
    p=Planet()
    rep={'repeat':True,'fresh':False}[sys.argv[2]]
    result=[verify(p,q,v,rep) for k in sys.argv[3:] for v in read(Path(k))]
    print(json.dumps(result,indent=1,allow_nan=False))
