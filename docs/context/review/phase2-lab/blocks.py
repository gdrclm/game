"""Keep complete 40-slot wind blocks; aggregate matching conditions from other slots only."""
from pathlib import Path
import json
import sys
import numpy as np
from arco import field,DATES,SAMPLES
from ice import centres

HERE=Path(__file__).parent
KEYS=('temperatureK','vapourKgM2','pressurePa','vectorMps','sinLat','cosSeason','sinSeason')
Q=4
PER=9
WIDTH=40
LEVELS=(17.2,24.5)


def context(a):
    assert a.shape[1:]==(Q,PER,WIDTH)
    total=a.sum(3,dtype=np.float64)
    # Summation by disjoint slices excludes rounding leakage from a target.
    return np.stack([total[:,:,:i].sum(2)+total[:,:,i+1:].sum(2) for i in range(PER)],2)/((PER-1)*WIDTH)


def samples(speed,level):
    if not (np.isfinite(speed).all() and (speed>=0).all() and speed.shape[-1]==WIDTH):
        raise ValueError('incomplete wind')
    a=speed>=level
    begins=(a[:,1:]&~a[:,:-1]).sum(1)
    count=a.sum(1)
    stats=np.stack([count>0,count,begins,np.zeros(len(a)),np.zeros(len(a)),np.zeros(len(a)),speed.max(1)],1)
    sel=np.flatnonzero(count)
    for i in sel:
        edges=np.diff(np.r_[False,a[i],False].astype(np.int8))
        for lo,hi in zip(np.flatnonzero(edges==1),np.flatnonzero(edges==-1),strict=True):
            if lo>0 and hi<WIDTH:
                stats[i,3:6]+=(1,hi-lo,speed[i,lo:hi].max())
    return stats


def make(root,yr,source=''):
    sha=json.loads((HERE/'evidence'/f'arco{source}.json').read_text())
    def read(key):
        return field(root/'era',sha,yr,key)
    lon,lat,mask=map(read,('longitude/0','latitude/0','land_sea_mask/0.0'))
    assert np.allclose(lon,np.arange(128)*360/128,atol=1.e-10,rtol=0.)
    assert np.allclose(lat,(np.arange(64)+.5)*180/64-90,atol=1.e-10,rtol=0.)
    assert np.isfinite(mask).all() and mask.min()>=0 and mask.max()<=1+3*np.finfo(np.float32).eps
    dry=mask==0.
    row,col=np.where(dry)
    assert Q*PER*WIDTH==SAMPLES
    def select(data):
        return data[:,row,col].T.reshape(-1,Q,PER,WIDTH)
    def values(k):
        a=select(read(k))
        if not np.isfinite(a).all():
            raise ValueError('missing '+k)
        return a
    coarseIce=read('sea_ice_cover')
    ice=centres(root/'ice',json.loads((HERE/'evidence'/f'ice{source}.json').read_text()),yr,lon,lat)
    checks=ice[:,row,col].T.reshape(-1,Q,PER)
    assert np.all((~np.isfinite(checks))|((checks>=0)&(checks<=1)))
    u=values('10m_u_component_of_wind')
    v=values('10m_v_component_of_wind')
    vector=np.hypot(context(u),context(v))
    speed=np.hypot(u.astype(float),v).reshape(-1,WIDTH)
    temp,vapour,pressure=[context(values(k)) for k in ('2m_temperature','total_column_water_vapour','mean_sea_level_pressure')]
    assert np.min(temp)>0 and np.min(vapour)>=0 and np.min(pressure)>0
    yrQuarter=np.broadcast_to(np.arange(4)[None,:,None],temp.shape)
    absolute=np.broadcast_to(np.sin(np.deg2rad(lat[col]))[:,None,None],temp.shape)
    coords=np.stack([temp,vapour,pressure,vector,absolute,np.array([1.,0.,-1.,0.])[yrQuarter],
                     np.array([0.,1.,0.,-1.])[yrQuarter]],3).reshape(-1,len(KEYS))
    rain=read('total_precipitation_6hr')
    assert np.isfinite(rain).all()
    negative=int((rain<0).sum())
    # Retain the signed accumulated precipitation and roundoff budget.
    receipt=dict(year=yr,openMaskCount=len(row),blocks=len(speed),iceMissing=int(np.sum(~np.isfinite(coarseIce))),
                 iceCentresMissing=int(np.sum(~np.isfinite(checks))),centresIce=int(np.sum(checks>0)),
                 negativeRain=negative,worstRainM=float(rain.min()),negativeSumM=float(rain[rain<0].sum(dtype=float)))
    yearly=rain.sum(0,dtype=np.float64)*1000
    np.savez(root/f'blocks-{yr}.npz',x=coords,speed=speed,gale=samples(speed,LEVELS[0]),storm=samples(speed,LEVELS[1]),
        ice=checks.ravel(),site=np.repeat(row*64+col,Q*PER),width=np.cos(np.deg2rad(lat[col])).repeat(Q*PER),
        year=np.full(len(speed),yr),annualPrecipKgM2=yearly,sea=mask,lat=lat,lon=lon)
    return receipt


def tests():
    a=np.ones((1,Q,PER,WIDTH))
    c=context(a)
    a[0,2,7,:]=100
    assert context(a)[0,2,7]==c[0,2,7] and context(a)[0,2,8]!=c[0,2,8]
    x=np.zeros((3,WIDTH))
    x[0,:3]=20.
    x[1,10:14]=24.5
    x[2,-2:]=25.
    result=samples(x,17.2)
    assert result[:,2].tolist()==[0.,1.,1.] and result[:,4].tolist()==[0.,4.,0.]
    assert samples(x,24.5)[:,3].sum()==1
    x[1,0]=np.nan
    try:
        samples(x,17.2)
    except ValueError:
        return
    raise AssertionError('missing data used as calm')


if __name__=='__main__':
    tests()
    print(json.dumps([make(Path(sys.argv[1]),year) for year in DATES],allow_nan=False,indent=1))
