"""One step on an isothermal plane. Distinguish convergence from cooling."""
from pathlib import Path
import numpy as np
from worlds import PAIRS,model,SHAPE
from thermo import DAY,air
import json,sys


def probe(src,data,i):
    info,g,*_=model(src,i)
    seed=info['seed']
    annual=np.load(data/f'{seed}.npz')['precip']
    # Unit column capacity, uniform initial saturation, zero surface exchange.
    one=np.ones(SHAPE)
    vapor,taken,rain,lost=air(g.flow,DAY/4,one,one,one*0,one*0)
    carrier,exit_mass=g.flow.advance(one,DAY/4)
    assert not taken.any() and not exit_mass and not lost
    assert np.array_equal(vapor+rain,carrier) and carrier.min()>0
    assert abs(float((vapor+rain-one).sum()))<1e-10
    # Conditional counterfactual only, no prognostic air field. Let capacity
    # travel with identical air mass instead of holding it fixed by location.
    carried_excess=np.maximum(vapor+rain-carrier,0)
    assert not carried_excess.any()
    peak=np.unravel_index(annual.argmax(),SHAPE)
    return dict(seed=seed,peakYX=list(map(int,peak)),fixedCapacityExcess=float(rain.sum()),
        carriedCapacityExcess=float(carried_excess.sum()),atPeak=float(rain[peak]),
        wetCells=int(np.count_nonzero(rain)),maxRow=int(rain.sum(axis=1).argmax()),
        thirdYearMaxRow=int(annual.sum(axis=1).argmax()),
        shareAtPositiveConvergence=float(annual[rain>1e-14].sum()/annual.sum()))


if __name__=='__main__':
    src,data=map(Path,sys.argv[1:])
    print(json.dumps([probe(src,data,i) for i in range(len(PAIRS))],indent=1))
