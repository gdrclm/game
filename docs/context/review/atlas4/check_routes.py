"""Independent read-back of routes, closure lines and their physical sources."""
import sys
import json
from pathlib import Path
from collections import Counter
import numpy as np
from settings import HERE
from proof4 import read, Planet, load, fingerprint, unpack, reject
from simulation import save,emit
from routes4 import route,trace
from tiles import surface,N,components
from search4 import check_length
from sills import memberships,faces,classify
from pin import digest


def line(t,g,tokens,reference,km,closed):
    v=t.address(tokens)
    check_length(t,g,v,km,closed)
    if not np.array_equal(tokens[[0,-1]],reference):
        raise ValueError('wrong physical endpoints')
    return v


def readback(p,base,seed,test,result,t,obs,sections):
    file=base/f'{seed}-{test}.json'
    data=read(file)
    if result['evidence']!=fingerprint(data):
        raise ValueError('route evidence')
    lines=unpack(base/f'{seed}-{test}.npz')
    inp=data['input']
    assert data['owner']==route(dict(inp,closures=data['closures']))
    assert data['owner']['usefulness']['minimum']==.30
    assert data['owner']['operationalCost'] is None
    terminals={}
    for port in inp['ports']:
        point=t.portToken[port['port']]
        assert point.tolist()==port['cell']
        for k,v in zip(('id','water','hub'),(*point,port['core']),strict=True):
            assert terminals.setdefault(port[k],v)==v
        assert t.oceanId[port['port']]==t.ocean
    refs={v['id']:v for v in inp['physical']}
    names=set(refs)
    nautical={}
    def check(key,e,km,blocked=()):
        pair=[terminals[e['a']],terminals[e['b']]]
        closed=np.zeros(N,bool)
        closed[list(blocked)]=True
        tokens=lines[key]
        land=e['kind']=='land'
        if e['kind']=='landing':
            assert np.array_equal(tokens,pair)
            ids=t.address(tokens)
            where=np.flatnonzero((t.bank==ids[0])&(t.water==ids[1]))
            assert len(where)==1 and t.coastDistance[where[0]]==km
        else:
            ids=line(t,t.landNet if land else t.seaNet,tokens,pair,km,closed)
            if not land:
                nautical[key]=ids
        assert data['weather'][key]==trace(t,obs,ids,e['kind'])
        return ids
    for e in inp['physical']:
        check(e['id'],e,e['km'])
    byBlock={(tuple(k['banks']),tuple(k['block'])):k for k in sections}
    alias={k['id']:k for k in data['report']}
    count=0
    for effect in data['closures']:
        record=alias[effect['id']]
        cells=record['block']
        section=byBlock[tuple(record['banks']),tuple(cells)]
        assert section['type']==effect['type'] and section['km']==effect['width']
        assert effect['edge'] in effect['edges']
        expected={k for k,e in refs.items() if e['kind']=='sea' and np.isin(t.parent[nautical[k]],cells).any()}
        assert set(effect['edges'])==expected
        # A cut somewhere on the sphere is not evidence that these exact
        # endpoints have lost contact. Rebuild the contracted graph separately.
        parts=None
        if section['cut'] or any(v is None for v in effect['edges'].values()):
            mask=t.liquid.copy()
            mask[cells]=False
            parts=components(mask,p.i,p.j)
        for key,km in effect['edges'].items():
            if parts is not None:
                a,b=t.parent[nautical[key][[0,-1]]]
                assert parts[a]>=0 and parts[b]>=0
                assert (parts[a]!=parts[b])==(km is None)
            if km is None:
                assert section['cut']
                count+=1
                continue
            assert km>=refs[key]['km']-1.e-8
            tag=effect['id']+'__'+key
            names.add(tag)
            check(tag,refs[key],km,cells)
    assert names==set(data['weather'])==set(lines)
    assert all(v['mechanicalStormScore'] is None for v in data['weather'].values())
    if nautical:
        key=next(iter(nautical))
        tokens=lines[key]
        if len(tokens)>1:
            reject(line,t,t.seaNet,tokens,tokens[[0,-1]],refs[key]['km']+1.,np.zeros(N,bool))
            reject(line,t,t.seaNet,tokens,tokens[[0,-1]][::-1],refs[key]['km'],np.zeros(N,bool))
            reject(line,t,t.seaNet,tokens,tokens[[0,-1]],refs[key]['km'],t.parent[t.address(tokens)[0]]==np.arange(N))
    changes=[c for r in data['owner']['diagnostics'] for c in r['rows']]
    prices=[c for c in changes if c['after'] is not None]
    assert all(c['after']>=c['before']-1.e-6 for c in prices)
    measured=len(data['owner']['links'])
    assert len(set(q[0] for q in data['owner']['links']))==measured
    return dict(lines=len(lines),closures=len(data['closures']),testedEdges=sum(len(c['edges']) for c in data['closures']),
                removedLanes=count,measured=measured,losses=len(changes)-len(prices),
                alternatePort=sum(c['otherPath'] for c in prices),
                priced=sum(c['after']>c['before'] for c in prices),
                distOnly=sum(c['alternativeKm']>c['km']+1.e-8 and c['after']==c['before'] for c in prices),
                validatedPhysicalRecords=len(names),weighting='arc length',gameWeather=None)


def run(p,y,seed,folder='joint'):
    base=y/folder
    report=read(base/f'{seed}-route-proof.json')
    cuts=read(base/f'{seed}-cuts.json')
    support=read(base/f'{seed}-identity.json')
    assert report['cuts']==fingerprint(cuts) and cuts['certificate']==fingerprint(support)
    m,x,o=load(p,y,seed,folder,pinned=report['identity'])
    t=surface(p,x,o)
    sections=read(base/f'{seed}-sections.json')
    if fingerprint(sections)!=cuts['sections'] or cuts['identity']!=report['identity']:
        raise ValueError('another route graph')
    exact=faces(p,t)
    origins=memberships(support)
    for section,q in zip(sections,exact,strict=True):
        assert all(section[k]==v for k,v in q.items())
        assert (section['type'],section['family'])==classify(t,q,origins)
    result={k:readback(p,base,seed,k,report[k],t,o,sections) for k in ('linked','expanded')}
    return dict(seed=seed,identity=report['identity'],routeHash=fingerprint(report),**result)


if __name__=='__main__':
    p=Planet()
    print(json.dumps([run(p,Path(sys.argv[1]),int(s)) for s in sys.argv[2:]],allow_nan=False,indent=1))
