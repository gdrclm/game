"""Pinned small selection of public ARCO-ERA5 conservative fields; no model dependencies."""
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
from pathlib import Path
import json
import sys
import subprocess
import numpy as np
from numcodecs import Blosc

URL='https://storage.googleapis.com/gcp-public-data-arco-era5/ar/1959-2022-6h-128x64_equiangular_conservative.zarr'
META='5b080584f47fd1139358a1d08d4bbb073ab44b83bb14e2fc177b01aa92e4bcc5'
UNITS={'10m_u_component_of_wind':'m s**-1','10m_v_component_of_wind':'m s**-1',
       'mean_sea_level_pressure':'Pa','2m_temperature':'K','total_column_water_vapour':'kg m**-2',
       'sea_ice_cover':'(0 - 1)','total_precipitation_6hr':'m'}
DATES=(2019,2020,2021)
BASE=np.datetime64('1959-01-01')
SAMPLES=4*360


def sha(a):
    return sha256(a).hexdigest()


def acquire(root,key,base=URL):
    path=root/key
    if not path.is_file():
        path.parent.mkdir(exist_ok=True,parents=True)
        tmp=path.with_name(path.name+'.part')
        subprocess.run(['curl','-fsSL','--max-time','90','--retry','3','--retry-delay','2',
            '--max-filesize','2000000',base+'/'+key,'-o',str(tmp)],check=True)
        tmp.replace(path)
    return path.read_bytes()


def access(root,manifest,key):
    payload=(root/key).read_bytes()
    if sha(payload)!=manifest[key]:
        raise ValueError('reanalysis object mismatch')
    return payload


def decode(meta,key,raw):
    f=key.split('/')[0]
    spec=meta[f+'/.zarray']
    if spec['order']!='C' or spec['compressor']['id']!='blosc' or spec['filters']:
        raise ValueError('unexpected encoding')
    num=int(np.prod(spec['chunks']))
    kind=np.dtype(spec['dtype'])
    if len(raw)<16 or int.from_bytes(raw[4:8],'little')!=kind.itemsize*num or int.from_bytes(raw[12:16],'little')!=len(raw):
        raise ValueError('corrupt frame')
    values=np.frombuffer(Blosc().decode(raw),dtype=kind)
    return values.reshape(spec['chunks'])


def start(year):
    if year not in (*DATES,2018):
        raise ValueError('year')
    return int((np.datetime64(f'{year}-01-01')-BASE).astype(int))*4


def names(year,feature):
    begin=start(year)
    return [f'{feature}/{j}.0.0' for j in range(begin//40,(begin+SAMPLES+39)//40)]


def fetch(root,dates=DATES):
    root.mkdir(exist_ok=True,parents=True)
    metadata=acquire(root,'.zmetadata')
    if sha(metadata)!=META:
        raise ValueError('new metadata revision')
    meta=json.loads(metadata)['metadata']
    keys=['longitude/0','latitude/0','land_sea_mask/0.0','time/3']
    for k,u in UNITS.items():
        attr=meta[k+'/.zattrs']
        assert attr['units']==u and attr['_ARRAY_DIMENSIONS']==['time','longitude','latitude']
        assert meta[k+'/.zarray']['chunks']==[40,128,64]
        for y in dates:
            keys.extend(names(y,k))
    def one(key):
        raw=acquire(root,key)
        decode(meta,key,raw)
        return key,sha(raw)
    manifest={'.zmetadata':META}
    with ThreadPoolExecutor(max_workers=3) as pool:
        for i,(key,h) in enumerate(pool.map(one,sorted(set(keys)))):
            manifest[key]=h
            if i%50==0:
                print(i,key,file=sys.stderr,flush=True)
    return manifest


def field(root,manifest,year,name):
    if manifest['.zmetadata']!=META:
        raise ValueError('metadata')
    meta=json.loads(access(root,manifest,'.zmetadata'))['metadata']
    def obj(key):
        return decode(meta,key,access(root,manifest,key))
    if name not in UNITS:
        if name not in ('longitude/0','latitude/0','land_sea_mask/0.0','time/3'):
            raise ValueError('field name')
        return obj(name)
    series=np.concatenate([obj(key) for key in names(year,name)])
    j=start(year)%40
    out=series[j:j+SAMPLES]
    assert out.shape==(SAMPLES,128,64)
    return out


if __name__=='__main__':
    folder=Path(sys.argv[1])
    table=fetch(folder)
    t=field(folder,table,2019,'time/3')
    assert np.array_equal(t,np.arange(3*23011,4*23011)*6)
    print(json.dumps(table,sort_keys=True,indent=1))
