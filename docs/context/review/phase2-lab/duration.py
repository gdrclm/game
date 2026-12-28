"""Exact observation of a binary state on a fixed clock, including recovery of prior observations."""
import numpy as np
from pin import DAY,digest,SHAPE

FORMAT='activity-integer-v1'


def decode(seconds,n,changing):
    # The unrounded accumulation is a deterministic function of k, including
    # every IEEE addition on transition quarters. Prove the inverse is unique.
    if type(n)!=int or n<=0 or type(changing)!=bool or not np.isfinite(seconds).all():
        raise ValueError('bad clock')
    dt=(90*DAY)/n
    old=np.arange(n+1,dtype=float)*dt
    if changing:
        old[1:]=np.add.accumulate(np.full(n,dt))
    if not (np.diff(old)>0).all():
        raise ValueError('ambiguous duration')
    k=np.searchsorted(old,seconds)
    if np.any(k>n) or not np.array_equal(old[k],seconds):
        raise ValueError('off-clock duration')
    return k


def exact(k,n):
    if type(n)!=int or n<=0 or k.dtype.kind not in 'iu' or (k<0).any() or (k>n).any():
        raise ValueError('invalid activity count')
    # One division, including the exact full-quarter value for an always-active site.
    return k.astype(float)*(90*DAY)/n


class Measure:
    def __init__(self,g,n):
        self.grid=g
        self.n=n
        self.count=np.zeros((12,*SHAPE),np.int32)
        self.index=0
        self.revisions=[]

    def observe(self,step):
        if self.index+1!=step or step>12*self.n:
            raise ValueError('activity clock gap')
        a=self.grid.active
        if a.shape!=SHAPE or a.dtype!=np.bool_:
            raise ValueError('unobserved convection')
        self.count[(step-1)//self.n]+=a
        self.index=step

    def commit(self,j,obs):
        if j!=len(self.revisions) or self.index!=(j+1)*self.n:
            raise ValueError('wrong quarter')
        original=obs['activeSeconds']
        k=decode(original,self.n,bool(j%2))
        if not np.array_equal(self.count[j],k):
            raise ValueError('activity differs from measured clock')
        obs['activeSeconds']=fixed=exact(k,self.n)
        self.revisions.append(dict(difference=float(np.max(abs(original-fixed))),
            altered=int((original!=fixed).sum()),full=int((k==self.n).sum()),
            over=float(np.max(original,initial=90*DAY)-90*DAY),ticks=int(k.sum())))

    def proof(self):
        if len(self.revisions)!=12 or self.index!=12*self.n:
            raise ValueError('short event record')
        return dict(version=FORMAT,source=digest(self.count),quarters=self.revisions)


def verify(m,obs):
    n=m['steps']
    k=np.rint(obs['activeSeconds']*n/(90*DAY)).astype(np.int32)
    if not np.array_equal(exact(k,n),obs['activeSeconds']):
        raise ValueError('unconfirmed activity')
    check=m['activityClock']
    if (check['version']!=FORMAT or digest(k.reshape(12,*SHAPE))!=check['source']
        or any(v['ticks']!=q.sum() or v['full']!=(q==n).sum() for v,q in zip(check['quarters'],k,strict=True))):
        raise ValueError('duration receipt mismatch')


def controls():
    sizes=(1,3,671,758,1342,1516,4000,10000)
    report=[]
    for n in sizes:
        dt=(90*DAY)/n
        k=np.arange(n+1)
        for smooth in (False,True):
            t=np.zeros(n+1)
            if smooth:
                for j in range(1,n+1):
                    t[j]=t[j-1]+dt
            else:
                t=k*dt
            recovered=decode(t,n,smooth)
            assert np.array_equal(recovered,k)
            fixed=exact(recovered,n)
            assert fixed[0]==0 and fixed[-1]==90*DAY and np.diff(fixed).min()>0
            report.append(dict(n=n,smooth=smooth,fullError=float(t[-1]-90*DAY),
                maxError=float(abs(fixed-t).max()),outside=int((t>90*DAY+1.e-7).sum())))
            for bad in [np.nextafter(t,np.inf),np.array([np.nan]),np.array([-.1]),np.array([(n+1)*dt])]:
                try:
                    decode(bad,n,smooth)
                except ValueError:
                    continue
                raise AssertionError('unregistered duration')
    assert next(t for t in report if t['n']==1342 and t['smooth'])['outside']==1
    return dict(format=FORMAT,cases=report,negative=4*len(report))


if __name__=='__main__':
    import json
    print(json.dumps(controls(),indent=1))
