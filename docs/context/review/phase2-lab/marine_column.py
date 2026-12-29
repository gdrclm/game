"""Isolated pressure-column experiment. Same moisture capacity, terrain, thermals and face transfers."""
import numpy as np
from condensable import Limited
from exchange4 import Overturn,ZERO
from air_record import Witness,BLOCKS,N,span,content
from profile_holdout import accepted,FIXED,EXT,sha

VERSION='lab-marine-partition-1'
ARMS=('partition','contact','coupled')
PARTS=('lowerVapour','upperVapour','lowerCapacity','upperCapacity')


def policy(arm):
    if arm not in ARMS:
        raise ValueError('unknown column experiment')
    k=accepted()
    assert k['land']==1. and 0<k['sea']<1.
    return dict(owner=VERSION,arm=arm,relation=sha(FIXED.read_bytes()),test=sha(EXT.read_bytes()),
                marine=k['sea'] if arm!='contact' else 1.,land=1.,boundary=arm!='partition')


class Transport(Limited):
    def __init__(self,*args,arm,**kwargs):
        self.exchange=policy(arm)
        super().__init__(*args,**kwargs)

    def summary(self):
        return {**super().summary(),'version':VERSION,'exchange':self.exchange}


class Marine(Overturn):
    """Preserve donor ownership before transport, including the two-box bound on new supply."""
    def __init__(self,c,b,dt,parts,g):
        super().__init__(c,b,dt,parts,g)
        rule=g.partition
        if not (rule['owner']==VERSION and rule['land']==1. and 0<rule['marine']<=1. and
                np.isin(g.wet,[0.,1.]).all() and g.wet.shape==c.capacity.shape):
            raise ValueError('invalid surface or calibration')
        self.original=(self.up,self.down)
        self.water=g.wet==1.
        self.k=rule['marine']
        self.local=rule['boundary']
        self.evap=-np.expm1(-dt*c.potential/self.lo)*(c.t>=ZERO)

    def request(self,x,y,frac):
        # Warm, snow-free mask belongs to the existing surface balance. The fractional
        # coefficient is integrated against its own reservoir, not a rescaled flux.
        regular=np.maximum(self.cap-(x+y),0)*frac
        if not self.local:
            return regular
        contact=np.maximum(0.,self.lo-x)*self.evap
        return np.where(self.water,contact,regular)

    def mix(self,x,y):
        if self.k==1.:
            return super().mix(x,y)
        z=x+y
        filled=np.minimum(z,self.lo+self.hi)
        # Evaluate the physical root divided by stock directly. This also covers
        # empty and subnormal columns without dividing two subnormals.
        b=self.lo+self.k*self.hi+(1-self.k)*filled
        f=2*self.lo/(b+np.sqrt(b*b-4*(1-self.k)*filled*self.lo))
        # When already supersaturated, spend the actual excess by the native
        # condensation operator. Never throw excess away to meet a target.
        f=np.where(filled>=self.lo+self.hi,self.b,f)
        if not (np.isfinite(f).all() and np.all((f>=0)&(f<=1))):
            raise ArithmeticError('invalid column transfer')
        # Exchange.advance also reads these fractions to divide the *same* lower input.
        # Subsequent uptake can never exceed the residual capacity of either compartment.
        self.up=np.where(self.water,self.relax*(1-f),self.original[0])
        self.down=np.where(self.water,self.relax*f,self.original[1])
        return super().mix(x,y)


class PartitionWitness(Witness):
    column_version=VERSION

    def attach(self,s,clock,g,driver):
        if not isinstance(driver,Transport) or not np.isin(g.wet,[0.,1.]).all():
            raise ValueError('unbound marine column')
        g.partition=driver.exchange
        g.column_operation=Marine
        self.storage={name:np.zeros((4*BLOCKS,N)) for name in PARTS}
        return super().attach(s,clock,g,driver)

    def record(self,s):
        if self.last==self.clock.number:
            return
        super().record(s)
        step=self.last-8*self.n-1
        if step<0:
            return
        quarter,j=divmod(step,self.n)
        if quarter%2:
            index=j if quarter==1 else self.n-j-1
            q,b=(a[self.driver.lookup] for a in self.driver.cache[index][1:3])
        else:
            c,b=self.driver.pivots[quarter][:2]
            q=c.capacity
        if np.any((s.vapor>q*b+1.e-10)|(s.upper>q*(1-b)+1.e-10)):
            raise ValueError('supersaturated measurement')
        for k,r in span(step,self.n):
            for name,value in zip(PARTS,(s.vapor,s.upper,q*b,q*(1-b)),strict=True):
                self.storage[name][k]+=r*value.ravel()

    def finish(self,m,o,timeline):
        self.parts={name:(v/self.n).reshape(4,BLOCKS,N) for name,v in self.storage.items()}
        m.update(columnFields=content(self.parts))
        fields,atm,proof=super().finish(m,o,timeline)
        check(m,self.parts,atm)
        return fields,atm,proof


def check(m,parts,atm):
    rule=m['forcing']['exchange']
    if (m['version']!=VERSION or rule!=policy(rule['arm']) or
        not m['mode'].startswith(rule['arm']+'-') or not m['mode'].endswith('-ticks') or
        set(parts)!=set(PARTS) or m['columnFields']!=content(parts)):
        raise ValueError('foreign or damaged observed column')
    d,u,L,H=[parts[k] for k in PARTS]
    if not (all(r.shape==(4,BLOCKS,N) and np.isfinite(r).all() and r.min()>=0 for r in (d,u,L,H))
        and np.all((L>0)&(H>0)&(d<=L+1.e-10)&(u<=H+1.e-10))
        and np.allclose(d+u,atm['vapourKgM2'],rtol=1.e-12,atol=1.e-10)
        and np.allclose(L+H,atm['capacityKgM2'],rtol=1.e-12,atol=1.e-10)):
        raise ValueError('inconsistent vertical observation')
