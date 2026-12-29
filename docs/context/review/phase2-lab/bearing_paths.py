"""Isolate port selection with measured distances. No unobserved operational pressure in this assay."""
from copy import copy
from pathlib import Path
import numpy as np
import sys
import json
from bearing_source import sources,E,read,content,unpack,Planet,stored_clock,put
from physical_access import bind
from tiles import surface
from sills import terminals
from routes4 import graph,route
from proof4 import fingerprint
from simulation import save


def field(out,p,i):
    row,env,shores,measure=sources()[i]
    b=read(E/'bearing-source.json')[i]
    m,x,obs,_,f,_,proof=bind(p,out,row)
    d,packet,g,w,coords=stored_clock(out,shores,env)
    s=m['seed']
    raw=unpack(d/f'{s}-bearing.npz')
    t=surface(p,x,obs)
    assert b['profiles']==measure['sha'] and b['coast']==shores['sha'] and b['clock']==row['clock']
    assert np.array_equal(w['pairs'],t.portToken) and content(raw)==b['measure']
    assert np.array_equal(raw['pairs'],w['pairs']) and np.array_equal(w['slope'],t.shoreSlope)
    t.operable=w['wet']
    assert np.array_equal((g['signals'][g['link'],row['steps']-1::row['steps']]&1)>0,t.operable.T)
    return row,m,obs,t,g,raw,d


def assess(out,p,i):
    row,m,o,t,g,raw,d=field(out,p,i)
    s=m['seed']
    annual=(g['signals']&1).sum(1)[g['link']]
    frozen=content(dict(tokens=t.portToken,wet=t.operable,km=t.coastDistance,clear=t.clear,liquid=t.liquid))
    def run(name,slope):
        u=copy(t)
        u.shoreSlope=slope
        one,spread=terminals(p,u)
        assert np.isin(one,spread).all()
        source,paths,omitted,ref,nav=graph(p,u,o,m,spread,{'linksToAncestry':[]},True)
        assert m['streams']['macroGeographySeed']==source['macroSeed']
        assert route(source)['candidateRoutes']==ref['candidateRoutes']
        addresses={key:u.tokens[path] for key,path in paths.items()}
        selected=source['ports']
        labels=[r['port'] for r in selected]
        assert all(w['cell']==u.portToken[w['port']].tolist() and w['slope']==float(slope[w['port']]) for w in selected)
        assert not any(w['port'] in omitted['separateApproaches'] for w in selected)
        locked={**source,'ports':[{**v,'slope':float((raw['parentSlope'] if name=='fine'
                  else raw['reconstructedSlope'])[v['port']])} for v in selected]}
        assert route(locked)['candidateRoutes']==ref['candidateRoutes']
        physical={v['id']:v for v in source['physical']}
        stamp=dict(seed=s,origin=row['origin'],mesh=frozen,method=name,paths=content(addresses),
                   input=fingerprint(source),routes=fingerprint(ref['candidateRoutes']))
        file=d/f'{s}-paths-{name}'
        save(str(file)+'.npz',**addresses)
        sh=put(Path(str(file)+'.json'),dict(**stamp,physical=source,plans=ref['candidateRoutes']))
        assert content(unpack(str(file)+'.npz'))==stamp['paths']
        key={w['hub']:w['body'] for w in selected}
        corridors={}
        for q in ref['candidateRoutes']:
            a,b=q['nodePathIds'][0],q['nodePathIds'][-1]
            pair=tuple(sorted((key[a],key[b])))
            assert pair not in corridors
            trail=[]
            for src,dst,index in zip(q['nodePathIds'][:-1],q['nodePathIds'][1:],q['edgePathIds'],strict=True):
                edge=physical[index]
                assert {src,dst}=={edge['a'],edge['b']}
                arc=addresses[index] if edge['a']==src else addresses[index][::-1]
                if trail:
                    assert trail[-1]==arc[0]
                    trail.extend(arc[1:].tolist())
                else:
                    trail.extend(arc.tolist())
            if key[b]<key[a]:
                trail.reverse()
            corridors[pair]=(q['km'],fingerprint(trail),q['totalRouteCost'])
        print(s,name,len(one),len(spread),len(selected),len(corridors),nav.calls,flush=True,file=sys.stderr)
        summary=dict(**stamp,sha=sh,all=len(t.bank),one=len(one),spread=len(spread),chosen=len(selected),
            bodies=len(key),seaPaths=nav.calls,samples=len(corridors),omitted=len(omitted['unselected']),
            separate=len(omitted['separateApproaches']),closed=sum(int(annual[k]==0) for k in labels),
            snapshots=sum(int(not u.operable[:,k].any()) for k in labels),used=len(set(z for q in
                         ref['candidateRoutes'] for z in q['edgePathIds'])),distances=float(sum(v[0] for v in corridors.values())))
        return summary,set(one),set(spread),set(labels),corridors
    original=run('fine',t.shoreSlope)
    new=run('support',raw['parentSlope'])
    assert frozen==content(dict(tokens=t.portToken,wet=t.operable,km=t.coastDistance,clear=t.clear,liquid=t.liquid))
    left,right=original[-1],new[-1]
    same=sorted(set(left)&set(right))
    assert same
    def changes(a,b):
        return dict(shared=len(a&b),lost=len(a-b),new=len(b-a))
    v=[(abs(right[k][0]-left[k][0]),k) for k in same]
    _,k=max(v)
    return dict(seed=s,origin=row['origin'],initial=original[0],resolved=new[0],
       representative=changes(original[1],new[1]),sample=changes(original[2],new[2]),
       selected=changes(original[3],new[3]),connections=changes(set(left),set(right)),
       samePath=sum(right[h][1]==left[h][1] for h in same),
       differentDistance=sum(right[h][0]!=left[h][0] for h in same),
       differentPrice=sum(right[h][2]!=left[h][2] for h in same),
       maxChangeKm=dict(bodies=list(k),original=left[k][0],new=right[k][0]))


if __name__=='__main__':
    out=Path(sys.argv[1])
    ids=list(map(int,sys.argv[2:])) or [0,1]
    p=Planet()
    print(json.dumps([assess(out,p,i) for i in ids],indent=1,allow_nan=False))
