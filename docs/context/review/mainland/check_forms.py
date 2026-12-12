"""Small geometry controls for the diagnostic, independent of WorldGen."""
import numpy as np
from forms import describe

a=np.zeros((128,256),bool)
a[4:24,10:60]=True
a[20:70,100:120]=True
a[80:120,140:240]=True
d=describe(a)
assert [b['area'] for b in d['bodies']]==[4000,1000,1000]
assert [b['p4'] for b in d['bodies']]==[280,140,140]
assert all(abs(b['elongation']-2.5)<1e-10 for b in d['bodies'])
assert all(p['iou64']>.98 for p in d['pairs'])
assert {p['angleGap'] for p in d['pairs']}=={0,90}
y,x=np.indices(a.shape)
disk=describe((x-55)**2+(y-55)**2<=30**2)['bodies'][0]
assert disk['elongation']==1 and disk['compactness']>.85
assert disk['curvature8']<.05
a[:4,10]=True
assert sum(b['border'] for b in describe(a)['bodies'])==1
assert describe(~np.ones_like(a))==dict(bodies=[],pairs=[])
