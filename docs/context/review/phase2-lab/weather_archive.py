"""Source for the extension to mixed shore and dry sites. The 2017 rows are never training data."""
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
import json
import sys
import numpy as np
from arco import UNITS,META,BASE,SAMPLES,sha,decode,acquire,access
from blocks import context,Q,PER,WIDTH,KEYS
from proof4 import read
from ledger5 import content
from synoptic_cov import centers,kernel

E=Path(__file__).parent/'evidence'
FEATURES=('2m_temperature','total_column_water_vapour','mean_sea_level_pressure',
    '10m_u_component_of_wind','10m_v_component_of_wind')
HOLDOUT=2017
TRANSFER=2015
SURFACE_CHECK=2014
FEATURE_NAMES=(*KEYS,'landFraction','surroundingLand')
SITES=np.arange(128*64)
TRAIN=(2019,2020)


def offset(year):
    if year not in (*TRAIN,2018,2021,HOLDOUT,TRANSFER,SURFACE_CHECK):
        raise ValueError('unregistered observation year')
    return int(np.datetime64(f'{year}-01-01').astype(int)-BASE.astype(int))*4


def chunks(year,name):
    start=offset(year)
    return [f'{name}/{j}.0.0' for j in range(start//40,(start+SAMPLES+39)//40)]


def collect(folder,year=HOLDOUT):
    meta=acquire(folder,'.zmetadata')
    if sha(meta)!=META:
        raise ValueError('changed reanalysis schema')
    table=json.loads(meta)['metadata']
    keys=['longitude/0','latitude/0','land_sea_mask/0.0','time/3']
    for k in FEATURES:
        attr=table[k+'/.zattrs']
        assert attr['units']==UNITS[k] and attr['_ARRAY_DIMENSIONS']==['time','longitude','latitude']
        assert table[k+'/.zarray']['chunks']==[40,128,64]
        keys.extend(chunks(year,k))
    def record(key):
        raw=acquire(folder,key)
        decode(table,key,raw)
        return key,sha(raw)
    with ThreadPoolExecutor(max_workers=3) as pool:
        return {'.zmetadata':META,**dict(pool.map(record,keys))}


def surroundings(xyz,area,dry):
    if (dry.shape!=area.shape or np.min(dry)<0 or np.max(dry)>1 or not np.isfinite(dry).all()):
        raise ValueError('invalid surface fractions')
    cfg=read(E/'synoptic-cov.json')
    # Same spatial smoothing footprint as W3. L1 weighting by spherical cell area for a fraction.
    matrix=kernel(xyz,area,cfg['scaleChord'])
    w=np.sqrt(area)
    return np.clip((matrix@(w*dry))/(matrix@w),0.,1.)


def source(out,year):
    def manifest(year):
        k='' if year in (2019,2020,2021) else '-'+str(year)
        return read(E/f'arco{k}.json')
    receipt=manifest(year)
    assert receipt['.zmetadata']==META
    folder=out/'era'
    table=json.loads(access(folder,receipt,'.zmetadata'))['metadata']
    def fetch(k):
        return decode(table,k,access(folder,receipt,k))
    j=offset(year)%40
    times=fetch('time/3')
    begin=offset(year)-3*len(times)
    assert begin>=0 and np.array_equal(times[begin:begin+SAMPLES],6*(offset(year)+np.arange(SAMPLES)))
    def raw(k):
        a=np.concatenate([fetch(q) for q in chunks(year,k)])[j:j+SAMPLES]
        assert a.shape==(SAMPLES,128,64) and np.isfinite(a).all()
        return a.reshape(SAMPLES,-1).T.reshape(-1,Q,PER,WIDTH)
    lon,lat,land=map(fetch,('longitude/0','latitude/0','land_sea_mask/0.0'))
    assert np.allclose(lon,np.arange(128)*360/128,atol=1.e-10,rtol=0.)
    assert np.allclose(lat,(np.arange(64)+.5)*180/64-90,atol=1.e-10,rtol=0.)
    assert np.isfinite(land).all() and land.min()>=0 and land.max()<=1+3*np.finfo(np.float32).eps
    dry=np.minimum(land.ravel().astype(float),1.)
    xyz,w=centers(SITES)
    vicinity=surroundings(xyz,w,dry)
    u=raw(FEATURES[3])
    v=raw(FEATURES[4])
    vector=np.hypot(context(u),context(v))
    speed=np.hypot(u.astype(float),v)
    del u,v
    t,water,p=[context(raw(name)) for name in FEATURES[:3]]
    if np.min(t)<=0 or np.min(p)<=0 or np.min(water)<0:
        raise ValueError('nonphysical background')
    meta=(np.sin(np.deg2rad(lat))[SITES%64,None,None],
          np.array([1.,0.,-1.,0.])[None,:,None],np.array([0.,1.,0.,-1.])[None,:,None],
          dry[:,None,None],vicinity[:,None,None])
    x=np.stack((t,water,p,vector,*[np.broadcast_to(z,t.shape) for z in meta]),3)
    if year not in (HOLDOUT,TRANSFER,SURFACE_CHECK):
        idx=dry==0
        with np.load(out/f'blocks-{year}.npz') as prev:
            assert np.array_equal(prev['x'],x[idx,:,:,:len(KEYS)].reshape(-1,len(KEYS)))
            assert np.array_equal(prev['speed'],speed[idx].reshape(-1,WIDTH))
            assert np.array_equal(prev['site'],np.repeat(SITES[idx],Q*PER))
    return dict(x=x,speed=speed,area=w,dry=dry)


def split(data,first,last):
    select=(SITES//64>=first)&(SITES//64<last)
    return (data['x'][select].reshape(-1,len(FEATURE_NAMES)),data['speed'][select].reshape(-1,WIDTH),
            np.repeat(data['area'][select],Q*PER))


if __name__=='__main__':
    out=Path(sys.argv[1])
    if '--enroll' in sys.argv:
        year=SURFACE_CHECK if "--surface-check" in sys.argv else TRANSFER if '--transfer' in sys.argv else HOLDOUT
        info=collect(out/'era',year)
        receipt=E/f'arco-{year}.json'
        if receipt.is_file():
            assert read(receipt)==info
        else:
            with receipt.open('x') as f:
                print(json.dumps(info,sort_keys=True,indent=1),file=f)
        print(len(info),'archived chunks including the schema')
    else:
        for year in TRAIN:
            data=source(out,year)
            print(year,content(data),data['x'].shape)
