"""T0. Verify the actual former owner, including the two ends of the supported column."""
from types import SimpleNamespace
import numpy as np
import run_candidate  # Establish the clean candidate's import paths.
from condensable import Slice
from root_sections import Pair


def test():
    import run_air as air
    try:
        air.run(None,None,None,paired=True)
    except ValueError as exc:
        assert 'measured column' in str(exc)
    else:
        raise AssertionError('paired calculation without a profile')
    random=np.random.default_rng(4137)
    n=0
    for intervals in (1,3,20):
        # Repeated pressure knots are meaningful near clipped terrain.
        dp=np.r_[np.zeros((1,203)),np.cumsum(random.random((intervals,203)),axis=0)]
        dp[1:intervals,:5]=0
        dp[:,8:10]=0
        c=SimpleNamespace(dp=dp,dm=np.diff(dp,axis=0))
        q=random.random(dp.shape)
        prefix=np.r_[np.zeros_like(q[:1]),np.cumsum(.5*c.dm*(q[:-1]+q[1:]),axis=0)]
        i=np.r_[np.arange(203),random.integers(0,203,size=20000)]
        pair=Pair(c,i)
        top=dp[-1,i]
        a=top*random.random(len(i))
        cases=[(top*0,top*0),(top,top),(a,a),(a,top),(a,top+5.e-10)]
        for row in dp:
            u=row[i]
            cases.extend([(u,u),(np.maximum(0,np.nextafter(u,-np.inf)),np.nextafter(u,np.inf))])
        for lo,hi in cases:
            vals=(q,prefix)
            for x,y in zip(pair(vals,lo,hi),(lo,hi),strict=True):
                expected=Slice.bottom(c,vals,i,y)
                assert x.tobytes()==expected.tobytes()
                n+=len(x)
    bad=[
        lambda:Pair(c,i-1),lambda:Pair(c,i+203),lambda:Pair(c,i*1.),
        lambda:Pair(SimpleNamespace(dp=dp[::-1],dm=c.dm),i),
        lambda:Pair(SimpleNamespace(dp=dp,dm=c.dm+1),i),
        lambda:pair(vals,-a,top),lambda:pair(vals,a,top+1.e-6),
        lambda:pair(vals,top,a),lambda:pair(vals,a[:-1],top),
        lambda:pair(vals,a,top+np.nan),lambda:pair((q[1:],prefix),a,top),
        lambda:pair((q.astype(np.float32),prefix),a,top),
        lambda:pair((q+np.nan,prefix),a,top)]
    for fn in bad:
        try:
            fn()
        except ValueError:
            continue
        raise AssertionError('unsupported interval accepted')
    return dict(endpoints=n,negative=len(bad),requiresMeasuredColumn=True)


def actual(base):
    from time import perf_counter as clock
    import run_air as air
    import json
    seed=json.loads((base/'solid.json').read_text())['seed']
    p=air.Planet()
    m,s,c,g,b,driver,x,witness=air.prepare(p,base,seed,r=2,segments=16,refinement=1,profile=True,arm='coupled')
    frame=json.loads((base/run_candidate.MODE/(str(seed)+'.json')).read_text())
    assert m['origin']==frame['origin']
    witness.ticks=air.Measure(g,driver.n)
    f=driver.flow
    pair=Pair(f.column,f.link)
    def both(values,lo,hi):
        return tuple(f.column.bottom(values,f.link,t) for t in (lo,hi))
    timings=[0.,0.]
    calls=0
    def check(values,lo,hi):
        nonlocal calls
        answers={}
        for arm in ((0,1) if calls%2 else (1,0)):
            fn=(both,pair)[arm]
            before=clock()
            answers[arm]=fn(values,lo,hi)
            timings[arm]+=clock()-before
        calls+=1
        for a,b in zip(answers[0],answers[1],strict=True):
            assert a.tobytes()==b.tobytes()
        return answers[1]
    f.pair=check
    rows=[]
    for j in (0,1):
        ref=frame['seasons'][j]
        assert air.signature(s,g,c)==ref['start']
        stocks=s.stocks()
        obs,worst,_=air.advance(s,g,b,c,driver,j)
        witness.ticks.commit(j,obs)
        total=m['W']['equivalentDepth']*air.KGM*air.N
        proof=air.check_budget(stocks,s,obs,total)
        assert all(proof[k]==ref[k] for k in proof)
        assert air.season_signature(obs)==ref['source']
        assert air.signature(s,g,c)==ref['end']
        assert worst/total==ref['worst'] and worst/total<=1.e-9
        rows.append(dict(source=ref['source'],end=ref['end'],worst=worst/total,
                         calls=calls,reference=timings[0],joint=timings[1]))
    assert calls==2*driver.n
    return dict(seed=seed,origin=m['origin'],columns=f.column.dp.shape,addresses=len(f.link),
        endpoints=calls*len(f.link)*2,quarters=rows)


def quarters(base):
    import json,sys
    from time import perf_counter,process_time
    import run_air as air
    seed=json.loads((base/'solid.json').read_text())['seed']
    frame=json.loads((base/run_candidate.MODE/(str(seed)+'.json')).read_text())
    p=air.Planet()
    states={}
    for name in ('reference','joint'):
        m,s,c,g,b,driver,x,witness=air.prepare(p,base,seed,r=2,segments=16,refinement=1,profile=True,arm='coupled')
        assert m['origin']==frame['origin']
        witness.ticks=air.Measure(g,driver.n)
        if name=='joint':
            driver.flow.pair=Pair(driver.flow.column,driver.flow.link)
        states[name]=(s,c,g,b,driver,witness)
    total=frame['W']['equivalentDepth']*air.KGM*air.N
    results=[]
    for j in range(4):
        ref=frame['seasons'][j]
        for name in (reversed(states) if j%2 else states):
            s,c,g,b,driver,witness=states[name]
            assert air.signature(s,g,c)==ref['start']
            stocks=s.stocks()
            t,z=perf_counter(),process_time()
            obs,worst,_=air.advance(s,g,b,c,driver,j)
            cpu,elapsed=process_time()-z,perf_counter()-t
            witness.ticks.commit(j,obs)
            proof=air.check_budget(stocks,s,obs,total)
            assert all(proof[k]==ref[k] for k in proof)
            assert air.season_signature(obs)==ref['source']
            assert air.signature(s,g,c)==ref['end']
            assert worst/total==ref['worst'] and worst/total<=1.e-9
            results.append(dict(name=name,quarter=j,elapsed=elapsed,cpu=cpu,worst=worst/total,
                                end=ref['end'],source=ref['source']))
            print(name,j,cpu,elapsed,file=sys.stderr,flush=True)
    return dict(seed=seed,measurements=results)


if __name__=='__main__':
    import sys,json
    from pathlib import Path
    if sys.argv[2:]==['--clock']:
        print(json.dumps(quarters(Path(sys.argv[1])),indent=1,allow_nan=False))
        sys.exit(0)
    result=dict(unit=test())
    if len(sys.argv)>1:
        result['physical']=actual(Path(sys.argv[1]))
    print(json.dumps(result,allow_nan=False,indent=1))
