"""Read the two square charts at their actual support. Coordinates do not imply navigation."""
import math
from collections import defaultdict
import numpy as np

W,H,S=2048,1024,8
N=W*H//(S*S)


def within(x,n):
    if type(x)!=int or not 0<=x<n:
        raise ValueError(f'address must be an integer in [0,{n})')
    return x


def across(x,y,direction):
    within(x,W)
    within(y,H)
    if direction=='west':
        return (x-1)%W,y
    if direction=='east':
        return (x+1)%W,y
    if direction=='north':
        return (x,y-1) if y else (W-1-x,0)
    if direction=='south':
        return (x,y+1) if y+1<H else (W-1-x,H-1)
    raise ValueError('unknown face')


def point(x,y):
    # Centre in regular display units, expressed in the generating charts.
    side=1 if x<W/2 else -1
    a=((x if side>0 else W-x)-W/4)/(W/4)
    b=(H/2-y)/(H/2)
    r=max(abs(a),abs(b))
    if not 0<r<1:
        raise ValueError('not a cell centre')
    angle=math.pi/(4*r)
    l=r*math.sqrt(2-r*r)
    return (side*(1-r*r),
        l*(math.copysign(math.cos(angle*b),a) if abs(a)>=abs(b) else math.sin(angle*a)),
        l*(math.copysign(math.cos(angle*a),b) if abs(b)>=abs(a) else math.sin(angle*b)))


class Grid:
    def __init__(self,z,fine,heights,radius):
        if (z.shape!=(N,) or not np.isfinite(z).all() or fine.ndim!=1 or fine.dtype.kind!='i'
              or not ((fine>=0)&(fine<N)).all() or len(fine)!=len(np.unique(fine))
              or heights.shape!=(len(fine),8,8) or not np.isfinite(heights).all()
              or not np.array_equal(heights>0,np.broadcast_to(z[fine,None,None]>0,heights.shape))
              or not math.isfinite(radius) or radius<=0):
            raise ValueError('invalid parent or signed elevation')
        self.worst=float(abs(heights.mean((1,2))-z[fine]).max(initial=0.))
        if self.worst>1.e-13:
            raise ValueError('regional elevations do not preserve parent mean')
        self.z,self.ids,self.heights,self.radius=z,fine,heights,radius
        self.rank=np.full(N,-1,np.int32)
        self.rank[fine]=np.arange(len(fine))
        self.ports={}
        self.lines=defaultdict(list)

    def decode(self,token):
        if type(token)!=int:
            raise ValueError('integer token required')
        k=within(-1-token if token<0 else token//64,N)
        rank=int(self.rank[k])
        if (rank<0)!=(token<0):
            raise ValueError('wrong resolution')
        x,y=k%256*S,k//256*S
        if rank<0:
            return k,x,y,S,float(self.z[k])
        dy,dx=divmod(token%64,S)
        return k,x+dx,y+dy,1,float(self.heights[rank,dy,dx])

    def token(self,x,y):
        k=within(x,W)//S+within(y,H)//S*256
        return -1-k if self.rank[k]<0 else k*64+y%S*S+x%S

    def raster(self):
        y,x=np.ogrid[:H,:W]
        k=(x//S+y//S*256).astype(np.int32)
        return np.where(self.rank[k]<0,-1-k,k*64+(y%S)*S+(x%S)).astype('<i4')

    def faces(self,t):
        _,x,y,n,_=self.decode(t)
        result={}
        for name,xx,yy in [('west',x,y),('east',x+n-1,y),('north',x,y),('south',x,y+n-1)]:
            # Faces can share an opposite token at a corner. Keep directions distinct.
            cells=[self.token(*across(xx+(j if name in ('north','south') else 0),
                     yy+(j if name in ('east','west') else 0),name)) for j in range(n)]
            result[name]=list(dict.fromkeys(cells))
        return result

    def point(self,t):
        _,x,y,s,_=self.decode(t)
        return point(x+s/2,y+s/2)

    def distance(self,u,v):
        # Caller must check actual overlap before interpreting a distance as an edge.
        a,b=self.point(u),self.point(v)
        return 2*self.radius*math.asin(min(1.,math.dist(a,b)/2))

    def connect(self,landings,lanes):
        for a,b,link,profile in landings:
            if (self.decode(a)[-1]<=0 or self.decode(b)[-1]>0 or (a,b) in self.ports
                or type(profile)!=int or profile<0 or type(link)!=int or link<0
                or b not in {v for row in self.faces(a).values() for v in row}):
                raise ValueError('invalid landing')
            self.ports[(a,b)]=(link,profile)
        for rid,cells in lanes:
            if not isinstance(rid,str) or len(cells)<2 or len(set(cells))!=len(cells):
                raise ValueError('invalid physical line')
            for j,t in enumerate(cells):
                self.decode(t)
                if j:
                    u=cells[j-1]
                    if t not in {v for row in self.faces(u).values() for v in row}:
                        raise ValueError('path skips a physical face')
                    if ((self.decode(u)[-1]>0)!=(self.decode(t)[-1]>0)
                        and (u,t) not in self.ports and (t,u) not in self.ports):
                        raise ValueError('unmeasured route landing')
                self.lines[t].append((rid,j))

    def record(self,t):
        k,x,y,n,z=self.decode(t)
        faces=self.faces(t)
        links=[]
        for target in sorted(set(j for row in faces.values() for j in row)):
            row=dict(token=target,km=self.distance(t,target))
            if (z>0)!=(self.decode(target)[-1]>0):
                bank=self.ports.get((t,target)) or self.ports.get((target,t))
                if bank is None:
                    raise ValueError('unmeasured shore')
                row.update(shoreContact=bank[0],coastalProfile=bank[1])
            links.append(row)
        return dict(token=t,parent=k,box=[x,y,n],areaShare=n*n/64,zV=z,xyz=self.point(t),
                    faces=faces,links=links,linePositions=list(self.lines.get(t,())))
