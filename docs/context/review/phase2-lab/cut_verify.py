"""Replay both alternative legs from their signed addresses independently of strategic eligibility."""
from collections import Counter
import numpy as np
from pathlib import Path
import sys,json
from cut_routes import E,read,load,Planet,PRIMARY,setup,bound,received,unpack,content,trace,ids,window,captured,put


def closures(st):
    s=st.s
    base,sections,grid,ticks,receipt=bound(st)
    track=next(a for a in read(E/'cut-routes.json') if a['i']==s.meta['i'])
    v=received(s.base,s.s,'detours',track['sha'])
    a=unpack(s.base/f'{s.s}-detours.npz')
    assert content(a)==v['paths']==track['paths']
    assert v['clock']==receipt['sha'] and v['support']==st.price['sha']
    assert [k['index'] for k in v['changes']]==[j for j,q in enumerate(sections) if q['hit']]
    assert a['start'][0]==0 and a['start'][-1]==len(a['tokens']) and (np.diff(a['start'])>0).all()
    return base,sections,grid,v,a,track


def replay(st):
    s,t=st.s,st.s.t
    routes,sections,grid,v,a,track=closures(st)
    observed=set()
    def restore(rec):
        k=rec['path']
        assert k not in observed and 0<=k<len(a['start'])-1
        observed.add(k)
        start,end=a['start'][k:k+2]
        tokens=a['tokens'][start:end]
        path=t.address(tokens)
        assert len(path)>0 and len(path)==len(np.unique(path))
        return path
    def verifySea(row,r,n,k,block):
        possible=captured(grid,'berths',n,k)
        assert (r is not None)==possible.any()
        if not possible.any():
            return
        x=restore(r)
        assert not np.isin(t.parent[x],block).any() and (t.z[x]<=0).all()
        assert np.array_equal(x[[0,-1]],t.water[row['landfall']])
        assert np.isclose(t.km[ids(st,x)].sum(),r['km'],rtol=1.e-12,atol=1e-10)
        assert (window(st,x)&possible).sum()==r['steps']>0
    for j,x in enumerate(routes):
        verifySea(x,v['fixed'][j]['shortest'],0,j,[])
    changes=[]
    counts=Counter()
    ratios=[]
    sample=[]
    ports=s.weather['coastalOpportunityMap']
    default=t.address([z['landingTokens'][1] for z in ports])
    assert np.all(t.z[default]<=0)
    for detour in v['changes']:
        n=detour['index']
        obs=sections[n]
        assert detour['id']==obs['id']
        live=s.calendar[:,obs['block']+obs['banks']].all(1)
        assert int(live.sum())==obs['open']
        block=set(obs['block'])
        touched=[]
        for j,u in enumerate(default):
            if (t.parent[u] in block or set(t.parent[t.seaNet.indices[t.seaNet.indptr[u]:t.seaNet.indptr[u+1]]])<=block):
                touched.append(j)
        variants=[]
        for r in detour['variants']:
            k=r['k']
            row=routes[k]
            verifySea(row,r['fixed'],n+1,k,obs['block'])
            original=t.address(row['tokens'])
            elapsed=int((live&window(st,original)).sum())
            cells=t.parent[original]
            hit=np.flatnonzero(np.isin(cells,obs['block']))
            assert len(hit)>0
            y=r['alternative']
            available=captured(grid,'network',n+1,k)
            assert (y is not None)==available.any()
            if y is not None:
                path=restore(y)
                assert np.array_equal(path[[0,-1]],original[[0,-1]])
                assert (window(st,path)<=available).all()
                check=trace(st,path,y['total'],obs['block'],False)
                assert all(v==y[j] for j,v in check.items())
                length=y['priceDistance']-row['priceDistance']
                charge=y['priceTransition']-row['priceTransition']
                relative=(y['total']-row['total'])/row['total']
                ratios.append(relative)
                assert np.isclose(relative,(charge+length)/row['total'])
                if y['km']<row['km']-1.e-8:
                    counts['shorter']+=1
                    counts['higherTransfer']+=int(charge>0)
                    counts['transferDominates']+=int(charge>length)
                sample.append([float(relative),n,k])
            variants.append(dict(k=k,aligned=elapsed,cell=int(cells[hit[0]])))
        changes.append(dict(index=n,primary=touched,lines=variants))
    assert observed==set(range(len(a['start'])-1))
    spec=dict(seed=s.s,i=s.meta['i'],version='lab-detour-check-1',source=track['sha'],paths=track['paths'])
    sha=put(s.base/f'{s.s}-detour-check.json',dict(**spec,changes=changes))
    print(s.s,len(observed),dict(counts),file=sys.stderr,flush=True)
    return dict(**spec,sha=sha,recovered=len(observed),pressure=dict(counts),peak=max(sample),
           relative=np.quantile(ratios,[0,.5,.95,1]).tolist())


if __name__=='__main__':
    out=Path(sys.argv[1])
    p=Planet()
    choices=list(map(int,sys.argv[2:])) or PRIMARY
    print(json.dumps([replay(setup(load(out,p,i))) for i in choices],allow_nan=False,indent=1))
