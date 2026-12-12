"""Observations on the fixed 256x128 macro lattice. No generator imports."""
import base64
import math
import zlib
import numpy as np
from scipy import ndimage
import contourpy

def decode(encoded):
    return np.frombuffer(zlib.decompress(base64.b64decode(encoded)), np.uint8).reshape(128,256)

def angle(a,b):
    return np.arctan2(a[:,0]*b[:,1]-a[:,1]*b[:,0],np.sum(a*b,axis=1))

def rings(mask):
    # Marching squares on a padded binary mask. Shoreline at half a cell.
    lines=contourpy.contour_generator(z=np.pad(mask.astype(float),1)).lines(.5)
    result=[]
    for line in lines:
        if len(line)<4:
            continue
        length=np.r_[0,np.cumsum(np.linalg.norm(np.diff(line,axis=0),axis=1))]
        n=round(length[-1])
        q=np.arange(n)*length[-1]/n
        pts=np.array([np.interp(q,length,axis) for axis in line.T]).T
        result.append((length[-1],pts))
    return sorted(result,key=lambda p:-p[0])

def coastline(mask):
    curves=rings(mask)
    perimeter=sum(c[0] for c in curves)
    length,pts=curves[0]
    out={}
    for k in (4,8):
        turns=angle(pts-np.roll(pts,k,axis=0),np.roll(pts,-k,axis=0)-pts)
        out['curvature'+str(k)]=float(np.mean(np.abs(turns))/(k*length/len(pts)))
    # Fit the 12-cell chord at each sample. A ray staying within one
    # cell along all eleven inner samples is straight at this resolution.
    direction=np.roll(pts,-12,axis=0)-pts
    deviation=np.zeros(len(pts))
    for k in range(1,12):
        rel=np.roll(pts,-k,axis=0)-pts
        deviation=np.maximum(deviation,np.abs(direction[:,0]*rel[:,1]-direction[:,1]*rel[:,0]))
    straight=(np.linalg.norm(direction,axis=1)>=10)&(deviation<=np.linalg.norm(direction,axis=1))
    out['straight12']=float(np.mean(straight))
    edge=np.pad(mask.astype(int),1)
    out['p4']=int(sum(np.abs(np.diff(edge,axis=k)).sum() for k in [0,1]))
    out['perimeter']=float(perimeter)
    out['pOverA']=float(perimeter/mask.sum())
    out['compactness']=float(4*np.pi*mask.sum()/perimeter**2)
    return out

def measure(mask,minimum=819):
    components,count=ndimage.label(mask)
    sizes=np.bincount(components.ravel())
    bodies=[]
    for i in np.flatnonzero(sizes>=minimum):
        if not i: continue
        body=components==i
        y,x=np.nonzero(body)
        xy=np.column_stack([x,y])
        cov=np.cov(xy.T,bias=True)+np.eye(2)/12
        vals,vec=np.linalg.eigh(cov)
        orientation=float(np.degrees(np.arctan2(*vec[::-1,1]))%180)
        item=dict(anchor=int(y[0]*256+x[0]),area=len(x),cx=float(x.mean()),cy=float(y.mean()),
            border=bool(body[[0,-1]].any() or body[:,[0,-1]].any()),
            elongation=math.sqrt(vals[1]/vals[0]),orientation=orientation,**coastline(body))
        bodies.append((item,body))
    return sorted(bodies,key=lambda x:-x[0]['area'])

def aligned(body,n):
    m,mask=body
    scale=math.sqrt(m['area'])/n
    theta=np.radians(m['orientation'])
    a,b=np.cos(theta),np.sin(theta)
    y,x=np.nonzero(mask)
    half=math.ceil((np.hypot(x-m['cx'],y-m['cy']).max()+1)/scale)
    u,v=np.meshgrid(np.arange(-half,half+1),np.arange(-half,half+1))
    ix=np.rint(m['cx']+scale*(a*u-b*v)).astype(int)
    iy=np.rint(m['cy']+scale*(b*u+a*v)).astype(int)
    keep=(ix>=0)&(ix<256)&(iy>=0)&(iy<128)
    keep[keep]=mask[iy[keep],ix[keep]]
    return set((u[keep]*65536+v[keep]).tolist())

def describe(mask,minimum=819):
    bodies=measure(mask,minimum)
    pairs=[]
    for i,(m,_) in enumerate(bodies):
        for j in range(i):
            b=bodies[j][0]
            diff=abs(m['orientation']-b['orientation'])
            pair=dict(anchors=[b['anchor'],m['anchor']],angleGap=min(diff,180-diff),areaRatio=m['area']/b['area'])
            for n in [32,64]:
                first=aligned(bodies[j],n)
                second=aligned(bodies[i],n)
                inter=max(len(first&second),len(first&{-p for p in second}))
                pair['iou'+str(n)]=inter/(len(first)+len(second)-inter)
            pairs.append(pair)
    return dict(bodies=[m for m,_ in bodies], pairs=pairs)
