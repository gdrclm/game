"""Independent time support, directional wind components and route authentication."""
import numpy as np
from lab5 import VERSION
from ledger5 import decode,content
from seeds import inputs
from pin import digest
from tiles import arc,N
from links5 import windows
from sensitivity5 import season_end
from routes4 import trace
from search4 import check_length


def pack(values):
    return np.packbits(values,axis=-1,bitorder='little')


def unroll(bits,length):
    return np.unpackbits(bits,axis=-1,count=length,bitorder='little').astype(bool)


def coastal(t):
    # All actual fine land/water interfaces, irrespective of the final lake observation.
    sign=t.z>0
    use=sign[t.i]^sign[t.j]
    a,b=t.i[use],t.j[use]
    land=np.where(sign[a],a,b)
    water=np.where(sign[a],b,a)
    valid=t.clear[t.parent[land]]
    assert np.array_equal(land[valid],t.bank) and np.array_equal(water[valid],t.water)
    return land,water,valid


def bitrows(rows):
    # Transpose with bounded storage. Each physical address gets its own binary clock.
    return np.concatenate([pack(rows[a:a+128].T) for a in range(0,len(rows),128)],axis=1)


class TimeSupport:
    def __init__(self,t,m,o,w,bits,ledger):
        self.n=n=m['steps']
        self.count=4*n
        self.dt=m['forcing']['seconds']
        self.t=t
        tick=ledger['tick']
        terminal=season_end(o,w)
        last=decode(tick[n-1::n])
        if not (np.array_equal(last[:,0],terminal>=273.15) and
                np.array_equal(last[:,2],o['open'][8:]>0) and np.array_equal(last[:,1],o['lake'][8:]>0)):
            raise ValueError('unsynchronized weather and water')
        # An observed warm sea or dry land can be traversed in the respective physical mode.
        self.active=np.empty((self.count,N),bool)
        for start in range(0,self.count,64):
            block=decode(tick[start:start+64])
            if np.any((block[:,1]&t.liquid)|(block[:,2]&~t.liquid)):
                raise ValueError('wrong state at a physical address')
            self.active[start:start+len(block)]=np.where(t.liquid,block[:,2],~block[:,1])
        self.columns=bitrows(self.active)
        self.storm={}
        for j,name in enumerate(('rain','gale','storm')):
            # Main event clock uses NumPy's big endian default within each byte.
            records=bits[8*n:,(N//8)*j:(N//8)*(j+1)]
            if not np.any(records):
                self.storm[name]=None
            else:
                self.storm[name]=np.concatenate([
                    pack(np.unpackbits(records[i:i+128],axis=1,bitorder='big').T)
                    for i in range(0,self.count,128)],axis=1)
        self.zero=np.zeros(self.columns.shape[1],dtype=np.uint8)

    def coasts(self):
        t=self.t
        land,sea,valid=coastal(t)
        a,b=t.parent[land],t.parent[sea]
        opened=self.columns[a]&self.columns[b]
        counts=np.bitwise_count(opened).sum(1)
        assert np.all(counts<=self.count)
        assert np.array_equal(unroll(opened[valid],self.count)[:,self.n-1::self.n].T,t.operable)
        # Compare against a separately evaluated intersection of masks on original addresses.
        for k in (0,self.n,self.n*2-1,self.count-1):
            value=(opened[:,k//8]>>(k%8))&1
            assert np.array_equal(value,self.active[k,a]&self.active[k,b])
        ocean=t.marine[b]
        return dict(total=len(land),blockedAtEnd=int((~valid).sum()),ever=int((counts>0).sum()),
            onOcean=int(np.sum(ocean&(counts>0))),activeAtEnd=int(np.sum(self.active[-1,a]&self.active[-1,b])),
            always=int((counts==self.count).sum()),blockedAtEndButOnceOpen=int(np.sum(~valid&(counts>0))),
            missedAtAllSeasonEnds=int(np.sum((counts[valid]>0)&~t.operable.any(0))),
            denominator=self.count,openSteps=int(counts.sum()),closedSteps=int(len(a)*self.count-counts.sum()),
            trueEdges=digest(t.tokens[land],t.tokens[sea]),signature=content(dict(valid=valid,open=opened)))

    def path(self,path):
        parents=np.unique(self.t.parent[path])
        opened=np.bitwise_and.reduce(self.columns[parents],axis=0)
        events=[np.bitwise_or.reduce(bit[parents],axis=0) if bit is not None else self.zero
                for bit in self.storm.values()]
        return np.stack((opened,*events))

    def observe(self,row):
        good,*events=unroll(row,self.count)
        result=windows(good)
        result.update(seconds=result['count']*self.dt,perSeason=good.reshape(4,self.n).sum(1).tolist(),
            endpoints=good[self.n-1::self.n].tolist(),
            weatherSteps={name:dict(any=int(active.sum()),during=int((active&good).sum()))
                          for name,active in zip(self.storm,events,strict=True)})
        return result


def prescribed_wind(p,m,o):
    # Reconstruct the air owner's actual forcing, distinct from the projected mass flux.
    source=inputs(m['seed'])
    assert source['streams']==m['streams']
    lon=np.arctan2(p.xyz[:,1],p.xyz[:,0])
    ids=np.rint(255*(.5+lon/(2*np.pi))).astype(int)+256*np.rint(127*(.5-p.lat/np.pi)).astype(int)
    u,v,s=[np.asarray(source['wind'][key+'Values'])[ids] for key in ('x','y','magnitude')]
    v3=(p.east*u[:,None]+p.south*v[:,None])*(5*s/np.hypot(u,v))[:,None]
    if digest(ids)!=m['flow']['addresses'] or digest(v3)!=m['flow']['wind']:
        raise ValueError('wind source')
    assert np.allclose(np.linalg.norm(v3,axis=1),o['windSpeed'],rtol=0.,atol=2.e-15)
    return v3


def dot(a,b):
    return np.sum(a*b,axis=1)


def directional(p,t,path,wind):
    # Parallel transport over the unique short parent-to-sample arc, then project
    # onto the forward tangent of each segment. Reversing travel negates this component.
    active=t.parent[path]
    src=p.xyz[active]
    points=t.xyz[path]
    raw=wind[active]
    w=raw-(dot(raw,points)/(1+dot(src,points)))[:,None]*(src+points)
    a,b=points[:-1],points[1:]
    length=arc(a,b)/1000.
    if len(path)<2 or np.any(length<=0):
        raise ValueError('zero length')
    normal=np.cross(a,b)
    normal/=np.linalg.norm(normal,axis=1)[:,None]
    along=np.stack([dot(q,np.cross(normal,pos)) for q,pos in ((w[:-1],a),(w[1:],b))])
    cross=np.stack([dot(w[:-1],normal),dot(w[1:],normal)])
    speed=np.stack([dot(raw[:-1],raw[:-1]),dot(raw[1:],raw[1:])])
    if not np.allclose(along**2+cross**2,speed,atol=1.e-11,rtol=0):
        raise ValueError('direction components')
    mean=lambda value:float(np.sum(value*length)/(2*length.sum()))
    return dict(forward=mean(np.maximum(0,along)),opposing=mean(np.maximum(0,-along)),
                lateral=mean(abs(cross)),peak=float(np.sqrt(speed.max())))


def movement(t,o,edge,token,observed,block=None):
    """Authenticate actual fine vertices instead of trusting an endpoint pair or a route ID."""
    path=t.address(token)
    kind=edge['kind']
    if path.ndim!=1 or len(path)<2 or kind not in ('landing','land','sea'):
        raise ValueError('unmeasured movement')
    if kind=='landing':
        if len(path)!=2:
            raise ValueError('landing length')
        i=np.flatnonzero((t.bank==path[0])&(t.water==path[1]))
        if len(i)!=1 or t.coastDistance[i[0]]!=edge['km']:
            raise ValueError('artificial shore contact')
    else:
        mask=np.zeros(N,bool)
        if block is not None:
            mask[block]=True
        check_length(t,t.seaNet if kind=='sea' else t.landNet,path,edge['km'],mask)
    if trace(t,o,path,kind)!=observed:
        raise ValueError('foreign or changed weather trace')
    return path
