"""Time support and censored wind runs from retained public NDBC NetCDF, no application to a world."""
import hashlib
import json
from pathlib import Path
import sys
import numpy as np
from scipy.io import netcdf_file
from lab5 import VERSION
from proof4 import fingerprint
from exchange4 import GALE,STORM
from thermo import ZERO,saturation

DIR=Path(__file__).parent
KEYS={'wind_spd':'meters/second','gust':'meters/second','wind_dir':'degrees_true',
      'air_pressure':'hPa','air_temperature':'degree_Celsius',
      'sea_surface_temperature':'degree_Celsius','dewpt_temperature':'degree_Celsius'}
STEP=600
HOUR=3600


def load(root,row):
    path=root/row['name']
    if hashlib.sha256(path.read_bytes()).hexdigest()!=row['sha256']:
        raise ValueError('NDBC hash')
    with netcdf_file(str(path),'r',mmap=False) as ds:
        if ds.station.decode()!=str(row['station']) or ds.variables['time'].units!=b'seconds since 1970-01-01 00:00:00 UTC':
            raise ValueError('NDBC source or clock')
        t=ds.variables['time'][:].astype('int64')
        data={}
        for name,unit in KEYS.items():
            src=ds.variables[name]
            if src.units.decode()!=unit:
                raise ValueError(name+' units')
            a=src[:].ravel().astype(float)
            a[a==src._FillValue]=np.nan
            assert a.shape==t.shape
            data[name]=a
    if not np.all(np.diff(t)>0):
        raise ValueError('ordering')
    # Preserve the physical clock. Never shift preceding December into January.
    inside=t.astype('datetime64[s]').astype('datetime64[Y]').astype(int)+1970==row['year']
    keep=inside&(t%STEP==0)
    return t[keep],{k:a[keep] for k,a in data.items()}


def usable(d):
    speed=d['wind_spd']
    if (speed<0).any() or (d['air_pressure']<=0).any():
        raise ValueError('measurement outside source domain')
    direction=d['wind_dir']
    if ((direction<0)|(direction>360)).any():
        raise ValueError('bearing')
    valid=np.isfinite(speed)&(np.isfinite(direction)|(speed==0))
    for k in ('air_pressure','air_temperature','dewpt_temperature'):
        valid&=np.isfinite(d[k])
    # Dew point over liquid, not frost point. For humidity calibration only
    # compare the shared liquid-law domain and keep rejected hours visible.
    liquid=(d['air_temperature']>=d['dewpt_temperature'])&(d['dewpt_temperature']>=0.)
    joint=valid&np.isfinite(d['sea_surface_temperature'])
    return joint,joint&liquid,valid,valid&liquid


def relative(t,dewpoint):
    if np.any(~np.isfinite(t+dewpoint)|(t<dewpoint)|(dewpoint<0.)):
        raise ValueError('liquid support')
    return saturation(dewpoint+ZERO)/saturation(t+ZERO)


def runs(t,speed,visible,threshold,step=STEP):
    # A finite sample represents a sample slot. Gaps are censored at either edge.
    if not (len(t)>0 and t.shape==speed.shape==visible.shape and np.all(np.diff(t)>0)):
        raise ValueError('timeline')
    if not np.all(np.isfinite(speed[visible])):
        raise ValueError('unknown speed')
    active=visible&(speed>=threshold)
    connected=(np.diff(t)==step)&visible[:-1]&visible[1:]
    inside=connected&active[:-1]&active[1:]
    starts=np.nonzero(active&~np.r_[False,inside])[0]
    stops=np.nonzero(active&~np.r_[inside,False])[0]
    left=np.r_[False,connected][starts]
    right=np.r_[connected,False][stops]
    complete=left&right
    sizes=stops-starts+1
    assert sizes.sum()==active.sum()
    at_risk=connected&~active[:-1]
    peak=[float(speed[i:j+1].max()) for i,j,c in zip(starts,stops,complete,strict=True) if c]
    return dict(observed=int(visible.sum()),above=int(active.sum()),opportunities=int(at_risk.sum()),
                onsets=int(left.sum()),censored=int((~complete).sum()),
                completed=int(complete.sum()),slots=sizes[complete].tolist(),peaks=peak)


def summarize(rows,step=STEP):
    hours=step/HOUR
    above=sum(r['above'] for r in rows)
    valid=sum(r['observed'] for r in rows)
    exposed=sum(r['opportunities'] for r in rows)
    starts=sum(r['onsets'] for r in rows)
    sizes=[v for r in rows for v in r['slots']]
    peaks=[v for r in rows for v in r['peaks']]
    return dict(observedSlots=valid,aboveSlots=above,observedHours=valid*hours,aboveHours=above*hours,
        observedFraction=above/valid if valid else None,
        onsets=starts,onsetsPerAtRiskDay=starts*24/(hours*exposed) if exposed else None,
        completeRuns=len(sizes),censoredRuns=sum(r['censored'] for r in rows),
        averageHours=float(np.mean(sizes))*hours if sizes else None,
        longestHours=max(sizes)*hours if sizes else None,
        meanPeak=float(np.mean(peaks)) if peaks else None,peak=max(peaks) if peaks else None)


def inspect(root,source):
    out=[]
    for row in source:
        if row.get('unavailable'):
            continue
        t,d=load(root,row)
        step=int(np.median(np.diff(t)))
        assert step in (STEP,HOUR)
        good,liquid,air,warm=usable(d)
        speed=d['wind_spd']
        wind=np.isfinite(speed)
        gust=d['gust']
        wsp=wind&np.isfinite(gust)
        V={}
        for key,bound in (('gale',GALE),('storm',STORM)):
            for suffix,visible in (('All',wind),('Joint',good),('Liquid',liquid),('Air',air),('AirLiquid',warm)):
                V[key+suffix]=runs(t,speed,visible,bound,step)
            V[key+'GustOnly']=int(np.sum(wsp&(gust>=bound)&(speed<bound)))
        out.append(dict(station=row['station'],rows=len(t),step=step,excluded=row['rows']-len(t),wind=int(wind.sum()),
                        missingSlots=int((366 if row['year'] in (2020,2024) else 365)*24*HOUR/step-len(t)),
                        informative=int(good.sum()),liquid=int(liquid.sum()),air=int(air.sum()),warm=int(warm.sum()),
                        peak=float(np.nanmax(speed)) if wind.any() else None,events=V))
    keys=[key for key,v in out[0]['events'].items() if isinstance(v,dict)]
    def pool(step):
        return {k:summarize([r['events'][k] for r in out if r['step']==step],step) for k in keys}
    return dict(pools=pool(STEP),hourly=pool(HOUR),stations=out)


def test():
    # Complete, censored at gap, censored at start, invalid measurement and equality.
    t=np.array([0,1,2,3,4,5,7,8,9,10,11,12])*STEP
    v=np.array([GALE,0,GALE,STORM,0,GALE,GALE,0,np.nan,GALE,0,GALE])
    visible=np.isfinite(v)
    r=runs(t,v,visible,GALE)
    assert r['slots']==[2] and r['peaks']==[STORM]
    assert (r['onsets'],r['censored'],r['above'])==(3,5,7)
    assert runs(t,v,visible,STORM)['slots']==[1]
    assert summarize([runs(t,v,np.zeros(len(v),bool),STORM)])['observedFraction'] is None
    assert summarize([runs(t,v*0,visible,STORM)])['observedFraction']==0.
    assert relative(np.array([5.]),np.array([5.])).item()==1.
    for fn in (lambda:runs(t,v,~visible,GALE),lambda:runs(t[::-1],v,visible,GALE),
               lambda:relative(np.array([2.]),np.array([3.]))):
        try:
            fn()
        except ValueError:
            continue
        raise AssertionError('unsafe observation accepted')


if __name__=='__main__':
    test()
    manifest=json.loads((DIR/'evidence'/'buoys.json').read_text())
    manifest.update(json.loads((DIR/'evidence'/'extra.json').read_text()))
    out=dict(manifest=fingerprint(manifest),stepSeconds=STEP,levels=[GALE,STORM],results={})
    for name in sys.argv[2:] or manifest:
        out['results'][name]=inspect(Path(sys.argv[1]),manifest[name])
    print(json.dumps(out,indent=1,allow_nan=False))
