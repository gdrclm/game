"""Saturation-limited face fractions on the dry flow of lab-layer-crossing-1."""
import numpy as np
from transit import MoistFlow,Transit
from layer_flow import LOW,HIGH,N
from thermo import G,specific

VERSION='lab-layer-crossing-2'


class Slice:
    """Bottom-up primitive on the original pressure knots. No monthly interpolated humidity."""
    def __init__(self,thermal,ids,mass):
        self.ids=ids
        m=mass[ids]
        self.m=m
        z=thermal.z.ravel()[ids]
        k=z.astype(int)
        idx=np.arange(len(ids))
        nodes=[]
        for phase in (0.,1.):
            lat=np.where(thermal.north,phase,1.-phase)
            raw=np.stack([thermal.level(j,lat) for j in range(21)]).reshape(21,2,-1)[:,:,ids]
            def clip(v):
                bottom=v[k,idx]+(z-k)*(v[k+1,idx]-v[k,idx])
                return np.where(np.arange(21)[:,None]<z,bottom,v)
            p,t=map(clip,[raw[:,0],raw[:,1]])
            nodes.append((p,t))
        (p,u),(other,v)=nodes
        assert np.array_equal(other,p)
        self.dp=(p[:1]-p)/G
        assert np.allclose(self.dp[-1],m,atol=1.e-8,rtol=0.)
        # At most the pressure range down to 7/8 of the shallowest open section is queried.
        self.p,self.u,self.v=p,u,v
        self.memo={}

    def prepare(self,src,maximum):
        required=np.zeros_like(self.m)
        np.maximum.at(required,src,maximum)
        if not (np.all(required>=0) and np.all(required<=self.m)):
            raise ValueError('outside barometric support')
        end=1+int(np.sum(self.dp[1:-1]<required,axis=0).max(initial=0))
        self.p,self.u,self.v,self.dp=[t[:end+1] for t in (self.p,self.u,self.v,self.dp)]
        self.dm=np.diff(self.dp,axis=0)
        if np.any(self.dp[-1]<required-1.e-9):
            raise ValueError('truncated column')
        self.memo.clear()

    def knots(self,phase):
        if not 0<=phase<=1:
            raise ValueError('unbound seasonal support')
        if phase in self.memo:
            return self.memo[phase]
        t=self.u+phase*(self.v-self.u)
        q=specific(t,self.p)
        prefix=np.vstack([np.zeros((1,q.shape[1])),np.cumsum(.5*self.dm*(q[1:]+q[:-1]),axis=0)])
        if phase in (0.,1.):
            self.memo[phase]=q,prefix
        return q,prefix

    def bottom(self,knots,i,y):
        if not (np.all(y>=0) and np.all(y<=self.dp[-1,i]+1.e-9)):
            raise ValueError('invalid mass interval')
        q,c=knots
        j=np.sum(self.dp[1:-1,i]<y,axis=0)
        rem=y-self.dp[j,i]
        dm=self.dm[j,i]
        f=np.divide(rem,dm,out=np.zeros_like(rem),where=dm>0)
        k=q[j,i]
        return c[j,i]+rem*(k+.5*f*(q[j+1,i]-k))


class ProfileFlow(MoistFlow):
    def __init__(self,p,mass,flux,height,above):
        super().__init__(p,mass,flux,height,above)
        src,dst,rate,up,down=self.slopes
        lower=np.where(flux>0,above[0],above[1])
        self.minAccess=lower
        self.bound=np.bincount(src,rate/lower,minlength=N)
        self.limit=min(self.limit,1./self.bound.max() if self.bound.max()>0. else np.inf)
        self.on_slope=np.flatnonzero(up|down)
        self.rise=up[self.on_slope]
        self.i=src[self.on_slope]
        self.j=dst[self.on_slope]
        self.receiver=self.received[self.on_slope]
        self.audit={'peakFraction':0.,'peakLayerExcess':0.,'stepsWithExcess':0,
                    'totalOver':0.,'totalChange':0.,'attempts':0}

    def configure(self,thermal):
        ids,back=np.unique(self.i,return_inverse=True)
        self.column=Slice(thermal,ids,self.mass)
        self.pair=None
        self.link=back.ravel()
        self.column.prepare(self.link,self.mass[self.i]-HIGH*self.minAccess[self.on_slope])

    def prepare(self,dt):
        super().prepare(dt)
        from scipy.sparse import csr_matrix
        src,dst,rate,up,down=self.slopes
        flat=~(up|down)
        co=rate[flat]*dt/self.mass[src[flat]]
        self.flat=csr_matrix((co,(dst[flat],src[flat])),shape=(N,N))
        self.flatOut=np.bincount(src[flat],co,minlength=N)
        self.offered=rate[self.on_slope]*dt
        if np.max(self.bound*dt)>1.+1.e-12:
            raise ValueError('face draw CFL')

    def sections(self,lo,hi,h,phase):
        # Rising side: B <= H. Descending side: A=M and B >= H.
        source=self.i
        mass=self.mass[source]
        low,high=lo.ravel()[source],hi.ravel()[source]
        A=mass.copy()
        A[self.rise]=self.lift.above(h)
        A=np.minimum(A,mass)
        if np.any(A<self.minAccess[self.on_slope]-1.e-8):
            raise ValueError('lost common opening')
        knots=self.column.knots(phase)
        # Below A and below B, measured from the ground in the donor column.
        left=mass-A
        right=mass-(1.-self.receiver)*A
        if self.pair is None:
            cut=self.column.bottom(knots,self.link,left)
            tail=self.column.bottom(knots,self.link,right)
        else:
            cut,tail=self.pair(knots,left,right)
        limited=np.maximum(cut,low)
        hh=high+low-np.maximum(tail,low)
        hl=np.maximum(0.,tail-limited)
        lh=np.maximum(0.,low-tail)
        ll=np.minimum(low,tail)-np.minimum(low,cut)
        if min(ll.min(),hh.min())< -1.e-10 or np.max(abs(hh+hl+lh+ll+cut-low-high))>1.e-9:
            raise ArithmeticError('inconsistent saturation intervals')
        return A,np.maximum(0.,hh),hl,lh,np.maximum(0.,ll)

    def transfer(self,x,y,lo,hi,share,h,phase,dt):
        if self.prepared!=dt:
            self.prepare(dt)
        a,hh,hl,lh,ll=self.sections(lo,hi,h,phase)
        factor=self.offered/a
        i,j=self.i,self.j
        low,high=lo.ravel()[i],hi.ravel()[i]
        l,r=x.ravel(),y.ravel()
        # First restrict tracer to each interval. Charge every donor exactly once.
        fromHigh=factor/high
        fromLow=factor/low
        lossLow=self.flatOut+np.bincount(i,(ll+lh)*fromLow,minlength=N)
        lossHigh=self.flatOut+np.bincount(i,(hl+hh)*fromHigh,minlength=N)
        bound=self.bound*dt
        if (np.max(lossLow-bound)>1.e-10 or np.max(lossHigh-bound)>1.e-10 or
                max(lossLow.max(),lossHigh.max())>1.+1.e-13):
            raise ArithmeticError('vapour outside donor budget')
        lowCan,highCan=fromLow*l[i],fromHigh*r[i]
        lower=ll*lowCan+hl*highCan
        upper=lh*lowCan+hh*highCan
        x1=l*np.maximum(0.,1.-lossLow)+self.flat@l+np.bincount(j,lower,minlength=N)
        y1=r*np.maximum(0.,1.-lossHigh)+self.flat@r+np.bincount(j,upper,minlength=N)
        # The reference and this arm have identical restoration of the dry masses.
        retain=np.bincount(self.src,(LOW-share)*self.f,minlength=N)
        residual=retain-self.sink
        positive=np.maximum(residual,0)
        negative=np.maximum(-residual,0)
        z=x1*(positive/(self.alo+positive))-y1*(negative/(self.ahi+negative))
        # Compare with a counterfactual using the same pre-crossing state and dry flux.
        old=self.f*(share*l[self.src]/self.alo[self.src]+(1.-share)*r[self.src]/self.ahi[self.src])
        used=(lower+upper)[self.rise]
        limit=(factor*(hh+hl+lh+ll))[self.rise]
        if np.any(used>limit+1.e-10):
            raise ArithmeticError('unsupported local moisture')
        excess=np.maximum(0.,old-limit)
        s=self.audit
        s['peakFraction']=max(s['peakFraction'],float(max(lossLow.max(),lossHigh.max())))
        s['peakLayerExcess']=max(s['peakLayerExcess'],float(excess.max(initial=0)))
        s['stepsWithExcess']+=int((excess>1.e-10).sum())
        s['totalOver']+=float(excess.sum())
        s['totalChange']+=float((old-used).sum())
        s['attempts']+=len(old)
        return (x1-z).reshape(x.shape),(y1+z).reshape(y.shape)


class Limited(Transit):
    flow_type=ProfileFlow

    def __init__(self,*args,**kwargs):
        super().__init__(*args,**kwargs)
        self.flow.configure(self.thermal)
        self.stats['faceBound']=float(self.flow.bound.max()*self.dt)

    def summary(self):
        return {**super().summary(),'version':VERSION}
