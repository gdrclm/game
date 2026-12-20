"""Diagnose persistent snow and warm terminal water independently of admission."""
from pathlib import Path
import sys,json
import numpy as np
from pin import PAIRS


def describe(t,seed):
    def arrays(mode):
        with np.load(t/mode/f'{seed}.npz') as raw:
            return dict(raw)
    a=arrays('planet')
    cold=np.all(a['temperature']<273.15,axis=0)
    z=a['z']
    closed=(z>0)&(a['down']<0)
    snow=a['snow'][-1]
    snowAt=int(snow.argmax())
    film=a['film'][-1]
    filmAt=int(film.argmax())
    # No snow outflow in the current law. Four prescribed seasons repeat.
    growth=a['snowfall'].sum(axis=0)-a['melt'].sum(axis=0)
    start=snow-growth
    assert start.min()>=-1e-8
    for k in range(4):
        assert np.allclose(start+a['snowfall'][k]-a['melt'][k],a['snow'][k],rtol=1e-11,atol=1e-8)
        start=a['snow'][k]
    def at(j):
        return dict(cell=j,altitudeV=float(z[j]),closed=bool(closed[j]),wetFraction=float(a['wetFraction'][0,j]),
            T=a['temperature'][:,j].tolist(),snow=a['snow'][:,j].tolist(),film=a['film'][:,j].tolist(),
            annualSnowfall=float(a['snowfall'][:,j].sum()),annualMelt=float(a['melt'][:,j].sum()))
    result=dict(seed=seed,coldCells=int(cold.sum()),closedCells=int(closed.sum()),
        coldNetGrowth=float(growth[cold].sum()/z.size),
        seasonalNetGrowth=float(growth[~cold].sum()/z.size),
        closedFilmShare=float(film[closed].sum()/film.sum()),snowMaximum=at(snowAt),
        filmMaximum=at(filmAt),sensitivity={})
    for other in ['fast','half']:
        b=arrays(other)
        result['sensitivity'][other]=dict(snowAtPrimaryPeak=float(b['snow'][-1,snowAt]),
            filmAtPrimaryPeak=float(b['film'][-1,filmAt]),
            relativeSnowL1=float(abs(snow-b['snow'][-1]).sum()/snow.sum()))
    return result


if __name__=='__main__':
    print(json.dumps([describe(Path(sys.argv[1]),w['integrated']['seed']) for w in PAIRS],
                     indent=1,allow_nan=False))
