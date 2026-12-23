"""Conservative integration at the transport CFL, with one continuous event clock."""
import numpy as np
import lab5
from hydro4 import integrate,kahan
from pin import DAY,SHAPE
from thermo import ZERO

# Classification by observation semantics, checked against every emitted key.
LAST={'snow','film','lake','open','wetFraction'}
MEAN={'temperature','windSpeed','saturation'}
PEAK={'maxRate','fallSpeedBound','inundated','rain_longest','gale_longest','storm_longest'}
ADD={'demand','airDeficit','sensible','heatUsed','precip','rain','snowfall','melt','sublimation',
     'evap','runoff','runoffSquared','streamDays','lakeDays','lakeEvap','filmEvap','snowDays',
     'conversion','condensation','returned','spill','terminal','convective','availableEnergy',
     'activeSeconds','starts',*[event+'_'+metric for event in ('rain','gale','storm')
                               for metric in ('hours','onsets')]}
assert len(ADD|MEAN|PEAK|LAST)==len(ADD)+len(MEAN)+len(PEAK)+len(LAST)==46


class Aggregate:
    """The output period is an observation bin. It is not a reset of the physical process."""
    def __init__(self):
        self.data={}
        self.error={k:np.zeros(SHAPE) for k in ('sensible','heatUsed','temperature')}
        self.k=0

    def append(self,o):
        if o.keys()!=LAST|ADD|PEAK|MEAN:
            raise ValueError('incomplete step observations')
        self.k+=1
        if self.k==1:
            self.data={k:v.copy() for k,v in o.items()}
            return
        for key,val in o.items():
            dest=self.data[key]
            if key in LAST:
                dest[:]=val
            elif key in PEAK:
                np.maximum(dest,val,out=dest)
            elif key in self.error:
                kahan(dest,self.error[key],val)
            elif key=='windSpeed':
                if not np.array_equal(dest,val):
                    raise ValueError('requires an independent transient wind clock')
            else:
                dest+=val

    def finish(self,n):
        if self.k!=n or n<=0:
            raise ValueError('incomplete window')
        out=self.data.copy()
        for key in ('temperature','saturation'):
            out[key]=out[key]/n
        # The source records snowfall and total; derive liquid once for a single rounding.
        assert np.allclose(out['rain'],out['precip']-out['snowfall'],rtol=1.e-11,atol=1.e-9)
        out['rain']=out['precip']-out['snowfall']
        return out


def advance(s,g,basin,clock,forcing,season,*,limit=None,fold=False):
    """Integrate fixed intervals unchanged. Re-evaluate the full source on changing intervals."""
    n=forcing.n
    count=n if limit is None else limit
    if type(count) is not int or count<1 or count>n or type(season) is not int or season not in range(4):
        raise ValueError('season')
    before=clock.number
    c,b,parts,mass=forcing.pivots[season]
    if not fold and (forcing.method=='legacy' or season%2==0):
        obs,worst=integrate(s,g,c,b,n,basin,parts,mass,clock,steps=count)
        durations=(c.t>=ZERO).astype(float)*count
        tempMin=tempMax=c.t.copy()
    else:
        agg=Aggregate()
        worst=0.
        tempMin=np.full(SHAPE,np.inf)
        tempMax=np.full(SHAPE,-np.inf)
        durations=np.zeros(SHAPE)
        for k in range(count):
            step,cut,support,air=forcing.step(season,k)
            row,err=integrate(s,g,step,cut,n,basin,support,air,clock,steps=1)
            agg.append(row)
            worst=max(worst,err)
            durations+=step.t>=ZERO
            np.minimum(tempMin,step.t,out=tempMin)
            np.maximum(tempMax,step.t,out=tempMax)
        obs=agg.finish(count)
    if count==n:
        # A step-integrated transition must preserve the AFGL seasonal temperature mean.
        assert np.allclose(c.t,obs['temperature'],atol=3e-13,rtol=0.)
    assert np.all(obs['temperature']>=tempMin-3e-13) and np.all(obs['temperature']<=tempMax+3e-13)
    seconds=durations*forcing.dt
    assert np.all(obs['streamDays']<=seconds/DAY+1e-8)
    assert np.all(obs['lakeDays']<=seconds/DAY+1e-8)
    assert before+count==clock.number
    return obs,worst,dict(warmSeconds=seconds,minK=tempMin,maxK=tempMax)
