"""No outcome leakage into its own seasonal covariates, no padded weather, explicit randomness."""
import numpy as np
from wind_analogues import aggregate,addresses,neighbours,STEP,SLOTS,W,GALE,event_matrix,metrics
from marine_observations import test

test()
t=np.datetime64('2022-01-01').astype('datetime64[s]').astype(int)+np.arange(SLOTS*W)*STEP
def fill(x):
    return np.full(len(t),x,dtype=float)
d=dict(air_pressure=fill(1012.),wind_dir=fill(180.),wind_spd=fill(3.),dewpt_temperature=fill(12.),
       air_temperature=fill(18.),sea_surface_temperature=fill(15.))
a,_=aggregate(t,d,2022,32.,'test')
assert len(a)==W
d['wind_spd'][120:132]=GALE
b,_=aggregate(t,d,2022,32.,'test')
assert np.array_equal(a[0][1],b[0][1]) and a[1][1]!=b[1][1]
events=metrics(event_matrix(np.array([b[0][2]]),GALE))
assert events['startsPerDay']==1/3 and events['meanHours']==2 and events['meanPeak']==GALE
d['wind_spd'][100]=np.nan
c,_=aggregate(t,d,2022,32.,'test')
assert len(c)==W-1 and c[0][0].endswith('/1')
d['air_pressure'][:SLOTS]=np.nan
assert not aggregate(t,d,2022,32.,'test')[0]
for bad in (lambda:addresses(-1,['x']),lambda:addresses(0,['x','x']),
            lambda:neighbours(np.zeros((1,7)),np.full((2,7),np.nan),1)):
    try:
        bad()
    except ValueError:
        continue
    raise AssertionError
print('observations, leakage, censoring, labels, missing state OK')
