"""A change in observation grouping must not change any physical state or event."""
from pathlib import Path
import sys
import json
import numpy as np
import lab5
from run5 import Planet,signature,season_signature
from proof4 import fingerprint,reject,read,unpack
from phaseclock import restore
from seasons5 import advance,Aggregate
from simulation import inputs,grid,Basins,SHAPE
from calendar5 import Schedule


def test(p,y,s):
    m=read(y/'joint'/f'{s}.json')
    a=unpack(y/'joint'/f'{s}-terrain.npz')
    state=unpack(y/'repeat'/f'{s}-before-1.npz')
    z=a['z'].reshape(SHAPE)
    driver=Schedule(p,z,inputs(s)['wind'],'legacy',1)
    empty=Aggregate()
    reject(empty.append,{'rain':np.zeros(SHAPE)})
    reject(empty.finish,0)
    reject(empty.finish,1)
    def segment(fold):
        g=grid(p,z,driver.flow,(z<=0).astype(float))
        basin=Basins(p,z,g.down,g.wet)
        base,clock=restore(g,m['steps'],state,1,m['seasons'][1]['start'])
        obs,worst,timing=advance(base,g,basin,clock,driver,1,limit=20,fold=fold)
        return signature(base,g,clock),np.stack(clock.history),obs,worst,timing
    start,events,x,w,spans=segment(False)
    end,actual,o,v,coverage=segment(True)
    assert np.array_equal(events,actual) and start==end
    assert o.keys()==x.keys() and season_signature(spans)==season_signature(coverage)
    altered={}
    for k in o:
        if np.array_equal(o[k],x[k]):
            continue
        assert np.allclose(o[k],x[k],rtol=1.e-12,atol=1.e-12),k
        altered[k]=float(np.max(abs(o[k]-x[k])))
    return dict(seed=s,snapshot=m['seasons'][1]['start'],source=fingerprint(m),end=end,
                unchangedPhysical=True,steps=len(events),equalKeys=len(o)-len(altered),
                rounding=altered,invalid=3)


if __name__=='__main__':
    p=Planet()
    print(json.dumps([test(p,Path(sys.argv[1]),s) for s in (1168653571,2027808484)],
                 allow_nan=False,indent=1))
