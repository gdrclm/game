"""Read the pre-registered pressure-level observations. The same six-hour samples as W4."""
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import numpy as np
import json
import sys
import subprocess
from arco import BASE,URL,META,decode,sha,access
from weather_archive import E,TRAIN,HOLDOUT,offset,SITES
from proof4 import read
from synoptic_cov import centers

MODULE='era-column-1'
YEARS=(*TRAIN,HOLDOUT)
F={'temperature':'K','specific_humidity':'kg kg**-1','surface_pressure':'Pa',
   '2m_temperature':'K','total_column_water_vapour':'kg m**-2'}
LEVELS=[50,100,150,200,250,300,400,500,600,700,850,925,1000]
FILE=E/'arco-profiles.json'
FRESH=2016
RESERVED=E/'arco-profiles-2016.json'


def window(y,q):
    if y not in (*YEARS,FRESH) or q not in range(4):
        raise ValueError('not a registered window')
    first=offset(y) if y!=FRESH else int(np.datetime64('2016-01-01').astype(int)-BASE.astype(int))*4
    return (first+360*q+180)//40


def path(k,j):
    return k+'/'+str(j)+('.0.0.0' if k in ('temperature','specific_humidity') else '.0.0')


def catalog(years=YEARS):
    allfiles=['.zmetadata','time/3','longitude/0','latitude/0','land_sea_mask/0.0','level/0']
    for y in years:
        for q in range(4):
            allfiles.extend(path(k,window(y,q)) for k in F)
    assert len(set(allfiles))==len(allfiles)
    return allfiles


def obtain(out,*,first=False,years=YEARS,file=FILE):
    d=out/'era'
    known={} if first else read(file)['files']
    def fetch(k):
        file=d/k
        if not file.exists():
            file.parent.mkdir(exist_ok=True,parents=True)
            tmp=file.with_name(file.name+'.part')
            subprocess.run(['curl','-fsSL','--max-time','120','--retry','3','--retry-delay','2',
                '--max-filesize','18000000',URL+'/'+k,'-o',str(tmp)],check=True)
            if not first and sha(tmp.read_bytes())!=known[k]:
                raise ValueError('source changed')
            tmp.replace(file)
        return k,sha(file.read_bytes())
    with ThreadPoolExecutor(max_workers=3) as pool:
        result=dict(pool.map(fetch,catalog(years)))
    old=read(E/'arco.json')|read(E/'arco-2017.json')
    # W4 registered the other variables (and the same geolocation).
    for k in result.keys()&old.keys():
        assert old[k]==result[k],k
    assert result['.zmetadata']==META
    receipt=dict(source=MODULE,url=URL,years=list(years),files=result)
    if first:
        with file.open('x') as f:
            f.write(json.dumps(receipt,indent=1)+'\n')
    else:
        assert receipt==read(file)
    return receipt


def setup(out,*,years=YEARS,file=FILE):
    files=read(file)
    if (files['source']!=MODULE or files['years']!=list(years) or files['url']!=URL or
        files['files']['.zmetadata']!=META or set(files['files'])!=set(catalog(years))):
        raise ValueError('incompatible pressure-level source')
    def bytes_(k):
        return access(out/'era',files['files'],k)
    info=json.loads(bytes_('.zmetadata'))['metadata']
    for k,u in F.items():
        rank=4 if k in ('temperature','specific_humidity') else 3
        assert info[k+'/.zattrs']['units']==u
        dims=info[k+'/.zattrs']['_ARRAY_DIMENSIONS']
        assert dims==['time']+(['level'] if rank==4 else [])+['longitude','latitude']
        assert info[k+'/.zarray']['chunks']==[40]+([13] if rank==4 else [])+[128,64]
    def data(k):
        return decode(info,k,bytes_(k))
    assert np.array_equal(data('level/0'),LEVELS)
    assert np.allclose(data('latitude/0'),(np.arange(64)+.5)*180/64-90,rtol=0.,atol=1.e-10)
    assert np.allclose(data('longitude/0'),np.arange(128)*360/128,rtol=0.,atol=1.e-10)
    ocean=data('land_sea_mask/0.0').ravel()==0.
    stamp=data('time/3')
    _,area=centers(SITES)
    def sample(year,q,part,*,sphere=False):
        if year not in years or part not in ('development','sector','held') or (part=='held')!=(year in (HOLDOUT,FRESH)):
            raise ValueError('wrong split')
        base=np.ones_like(ocean) if sphere else ocean
        pick=base if year in (HOLDOUT,FRESH) else base&(((SITES//64)<96)==(part=='development'))
        j=window(year,q)
        start=40*j-3*len(stamp)
        assert np.array_equal(stamp[start:start+40],6*(40*j+np.arange(40)))
        def field(k):
            a=data(path(k,j))
            v=a.reshape(*a.shape[:-2],-1)[...,pick]
            return np.moveaxis(v,1,0).reshape(len(LEVELS),-1).astype(float) if v.ndim==3 else v.ravel().astype(float)
        t,v,pressure,surface,column=map(field,F)
        weights=np.tile(area[pick],40)
        assert t.shape==v.shape==(13,len(weights)) and pressure.shape==surface.shape==column.shape==weights.shape
        if not all(np.isfinite(a).all() for a in (t,v,pressure,surface,column)):
            raise ValueError('missing profile')
        coast=data('land_sea_mask/0.0').ravel()[pick]
        assert coast.min()>=0 and coast.max()<=1+3*np.finfo(np.float32).eps
        return dict(year=year,quarter=q,part=part,block=j,t=t,q=v,p=pressure,surface=surface,column=column,
                    fraction=np.tile(np.minimum(1.,coast),40),w=weights)
    return sample


if __name__=='__main__':
    out=Path(sys.argv[1])
    receipt=obtain(out,first='--enroll' in sys.argv)
    get=setup(out)
    print(MODULE,len(receipt['files']),sum((out/'era'/k).stat().st_size for k in catalog()))
    for y in YEARS:
        for j in range(4):
            a=get(y,j,'held' if y==HOLDOUT else 'development')
            print(y,j,a['block'],len(a['w']),a['p'].min(),a['q'].min(),a['q'].max(),flush=True)
