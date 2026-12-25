"""Passive measurements, never an input to the reservoir operator."""
from hashlib import sha256
import numpy as np
from lab5 import VERSION
from simulation import State,N,SHAPE,DAY,save,emit
from thermo import ZERO
from proof4 import fingerprint

NAMES=('warm','flood','ocean','lake','flow','renewed')
FORMAT='atlas5-water-clock-1'


def content(arrays):
    h=sha256()
    for name,value in sorted(arrays.items()):
        h.update(f'{name}:{value.shape}:{value.dtype.str}\n'.encode())
        h.update(memoryview(np.ascontiguousarray(value)).cast('B'))
    return h.hexdigest()


class Recession:
    """Upper bound under no later liquid input. Does not spend the real inventory."""
    def __init__(self,l,s,d):
        if not (l.shape==s.shape==d.shape and l.ndim==1 and len(l)>0 and
                np.all(d<=1) and all(t.dtype==np.float64 and np.isfinite(t).all()
                and np.all(t>=0) for t in (l,s,d))):
            raise ValueError('liquid initial conditions')
        self.film,self.stream,self.d=l.copy(),s.copy(),d.copy()
        # Guard x - fl(d*x), including subnormals and cancellation near d=1.
        self.retained=(1.-d)+4*np.finfo(np.float64).eps

    @staticmethod
    def upper(y):
        return np.nextafter(y,np.inf)

    def advance(self,actual):
        if actual.shape!=self.d.shape or not np.isfinite(actual).all() or np.any(actual<0):
            raise ValueError('discharge')
        d,l,s=self.d,self.film,self.stream
        # The model's multiplication by d is monotone. Extra outward rounding
        # keeps ambiguous ulps out of the evidence even when a stock is tiny.
        send=np.where(s>0,self.upper(s*d),0.)
        tail=np.where(s>0,self.upper(s*self.retained),0.)
        self.stream=np.where(l>0,self.upper(tail+self.upper(l*d)),tail)
        self.film=np.where(l>0,self.upper(l*self.retained),0.)
        if not (np.isfinite(self.film).all() and np.isfinite(self.stream).all()):
            raise ArithmeticError('recession overflow')
        return np.nextafter(np.maximum(0.,actual-send),0.)


def masks(t,lake,liquid,src,out,new):
    warm=t.ravel()>=ZERO
    flood=lake.ravel()>0
    wet=warm&(liquid.ravel()>0)
    outgoing=np.zeros_like(warm)
    resupplied=np.zeros_like(warm)
    outgoing[src]=warm[src]&(out>0)
    resupplied[src]=warm[src]&(new>0)
    if np.any(resupplied&~outgoing) or np.any(flood&wet):
        raise ValueError('contradictory water evidence')
    return np.stack((warm,flood,wet,warm&flood,outgoing,resupplied))


class Observed(State):
    # The physical state owner signs exactly vars(self), in its original field order.
    __slots__=('observer',)

    def check(self,total):
        error=super().check(total)
        self.observer.record(self)
        return error


def observed_t(driver,season,j):
    if driver.method=='legacy' or not season%2:
        return driver.pivots[season][0].t
    key=j if season==1 else driver.n-1-j
    return driver.cache[key][0][driver.lookup]  # Already evaluated by the physical step.


class Ledger:
    def attach(self,s,clock,g,driver):
        if clock.number!=0 or hasattr(self,'clock'):
            raise ValueError('attach once at origin')
        self.clock,self.driver,self.last=clock,driver,0
        self.n=driver.n
        self.src=g.donor.copy()
        self.d=-np.expm1(-driver.dt/g.tau)
        if len(set(self.src.tolist()))!=len(self.src) or not np.isfinite(g.tau).all() or np.any(g.tau<=0):
            raise ValueError('donor or transit time')
        self.tick=np.empty((4*self.n,len(NAMES),N//8),dtype=np.uint8)
        self.fields={name:np.zeros((4,N)) for name in
                     ('startFilm','startStream','out','renewed','warmRenewed','warmDryOut','warmDryRenewed')}
        self.subnormal=0
        observed=Observed(**vars(s))
        observed.observer=self
        assert list(vars(s))==list(vars(observed)) and len(vars(s))==9
        return observed

    def record(self,s):
        now=self.clock.number
        if self.last==now:  # Redundant stock check at the interval boundary.
            return
        if now!=self.last+1 or now>12*self.n:
            raise ValueError('missing/out of order step')
        self.last=now
        i=now-8*self.n
        if i<0:
            return
        src=self.src
        wet=s.lake>0
        if np.any(wet&(s.land>0)):
            raise ValueError('retained film would invalidate the no-refill bound')
        # s.stream after routing is the pre-outflow stock of the *following* step.
        if i:
            season,j=divmod(i-1,self.n)
            out=self.prev*self.d
            excess=self.bound.advance(out)
            t=observed_t(self.driver,season,j)
            flags=masks(t,s.lake,s.liquid,src,out,excess)
            self.tick[i-1]=np.packbits(flags,axis=1,bitorder='little')
            warm=flags[0,src]
            accessible=warm&~flags[1,src]
            for k,value in zip(('out','renewed','warmRenewed','warmDryOut','warmDryRenewed'),
                               (out,excess,warm*excess,accessible*out,accessible*excess),strict=True):
                self.fields[k][season,src]+=value
            self.subnormal+=int(((out>0)&(out<np.finfo(float).tiny)).sum())
        self.prev=s.stream.ravel()[src]
        if i%self.n==0 and i<4*self.n:
            film=s.land.ravel()[src]
            self.bound=Recession(film,self.prev,self.d)
            self.fields['startStream'][i//self.n,src]=self.prev
            self.fields['startFilm'][i//self.n,src]=film

    def write(self,tag,manifest,data,timeline):
        if self.last!=12*self.n or self.clock.number!=self.last:
            raise ValueError('incomplete clock')
        fields=dict(tick=self.tick,**self.fields)
        proof=dict(format=FORMAT,names=list(NAMES),version=VERSION,source=fingerprint(manifest),
                   seed=manifest['seed'],mode=manifest['mode'],steps=self.n,
                   subnormal=self.subnormal,hash=content(fields))
        confirm(proof,fields,manifest,data,timeline)
        save(str(tag)+'-chronology.npz',**fields)
        emit(str(tag)+'-chronology.json',proof)
        return proof


def decode(tick):
    return np.unpackbits(tick,axis=-1,bitorder='little').astype(bool)


def confirm(proof,fields,m,o,w):
    return confirm_version(proof,fields,m,o,w,VERSION,FORMAT)


def confirm_version(proof,fields,m,o,w,version,schema):
    n=m['steps']
    shape=(4*n,len(NAMES),N//8)
    expected={'tick','startFilm','startStream','out','renewed','warmRenewed','warmDryOut','warmDryRenewed'}
    if (set(fields)!=expected or fields['tick'].shape!=shape or fields['tick'].dtype!=np.uint8 or
            m['version']!=version or proof!=dict(format=schema,names=list(NAMES),version=version,
            source=fingerprint(m),seed=m['seed'],mode=m['mode'],steps=n,subnormal=proof.get('subnormal'),
            hash=content(fields)) or type(proof.get('subnormal'))!=int or not 0<=proof['subnormal']<=4*n*N):
        raise ValueError('incompatible water clock')
    for k,v in fields.items():
        if k!='tick' and not (v.shape==(4,N) and v.dtype==np.float64 and np.isfinite(v).all() and np.all(v>=0)):
            raise ValueError('ledger '+k)
    for k,l in [('renewed','out'),('warmRenewed','renewed'),('warmDryOut','out'),
                ('warmDryRenewed','warmDryOut'),('warmDryRenewed','warmRenewed')]:
        if np.any(fields[k]>fields[l]):
            raise ValueError('flux ordering')
    if not np.array_equal(fields['out'],o['runoff'][8:]):
        raise ValueError('different flux')
    dt=m['forcing']['seconds']
    for season in range(4):
        k=8+season
        total=np.zeros((len(NAMES),N),dtype=np.int64)
        interval=fields['tick'][season*n:(season+1)*n]
        for j in range(0,n,32):
            rows=decode(interval[j:j+32])
            total+=rows.sum(0)
            warm,wet,sea,lake,flow,new=rows.transpose(1,0,2)
            if np.any((new&~flow)|(flow&~warm)|(sea&(~warm|wet))|(lake^(warm&wet))):
                raise ValueError('availability mask')
        if not (np.array_equal(total[0]*dt,w['warmSeconds'][k]) and
                np.allclose(total[3]*(dt/DAY),o['lakeDays'][k],rtol=0.,atol=1.e-8) and
                np.allclose(total[4]*(dt/DAY),o['streamDays'][k],rtol=0.,atol=1.e-8) and
                np.array_equal(wet[-1],o['lake'][k]>0) and np.array_equal(sea[-1],o['open'][k]>0)):
            raise ValueError('inconsistent interval or endpoint')
        if np.any((total[5]>0)!=(fields['warmRenewed'][season]>0)):
            raise ValueError('inconsistent flux support')
    return True
