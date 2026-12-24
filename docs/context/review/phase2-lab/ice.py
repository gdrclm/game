"""Independent mid-block sampling of the ARCO 0.25 degree original assimilation grid."""
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import sys
import json
import numpy as np
from arco import acquire,decode,sha,DATES,access

URL='https://storage.googleapis.com/gcp-public-data-arco-era5/ar/full_37-1h-0p25deg-chunk-1.zarr-v3'
# Only the subset schema is pinned: the complete archive keeps growing.
VARS=('time','longitude','latitude','sea_ice_cover')


def hours(y):
    start=int((np.datetime64(f'{y}-01-01')-np.datetime64('1900-01-01')).astype(int))
    return (start+np.arange(5,360,10))*24


def schema(root):
    data=json.loads(acquire(root,'.zmetadata',URL))['metadata']
    info={k:v for k,v in data.items() if k.split('/')[0] in VARS and k.endswith(('/.zarray','/.zattrs'))}
    for v in info.values():
        if 'shape' in v and v['shape'][0]>100000:
            v['shape'][0]=None
    assert info['sea_ice_cover/.zarray']['chunks']==[1,721,1440]
    assert info['time/.zattrs']['units']=='hours since 1900-01-01 00:00:00'
    return info


def fetch(root,dates=DATES):
    meta=schema(root)
    assert meta['time/.zarray']['chunks']==[67706]
    times=np.concatenate([hours(y) for y in dates])
    keys=['longitude/0','latitude/0']+[f'time/{q}' for q in np.unique(times//67706)]
    keys.extend(f'sea_ice_cover/{t}.0.0' for t in times)
    def one(name):
        data=acquire(root,name,URL)
        values=decode(meta,name,data)
        if name.startswith('time/'):
            assert np.array_equal(values,np.arange(len(values))+int(name.split('/')[1])*67706)
        return name,sha(data)
    with ThreadPoolExecutor(max_workers=3) as pool:
        return dict(schema=sha(json.dumps(meta,sort_keys=True).encode()),data=dict(pool.map(one,keys)))


def centres(root,manifest,y,lon,lat):
    meta=schema(root)
    if sha(json.dumps(meta,sort_keys=True).encode())!=manifest['schema']:
        raise ValueError('ice schema')
    def reader(name):
        return decode(meta,name,access(root,manifest['data'],name))
    x=reader('longitude/0')
    v=reader('latitude/0')
    assert np.array_equal(x,np.arange(1440)/4)
    assert np.array_equal(v,90-np.arange(721)/4)
    i=np.argmin(abs(x[None,:]-lon[:,None]),axis=1)
    j=np.argmin(abs(v[None,:]-lat[:,None]),axis=1)
    assert max(np.max(abs(lon-x[i])),np.max(abs(lat-v[j])))<=.125+1e-10
    return np.stack([reader(f'sea_ice_cover/{t}.0.0')[0,j[None,:],i[:,None]] for t in hours(y)])


if __name__=='__main__':
    print(json.dumps(fetch(Path(sys.argv[1])),sort_keys=True,indent=1))
