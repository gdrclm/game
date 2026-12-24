"""Download predeclared public NDBC records into scratch, never the canonical world."""
from hashlib import sha256
from pathlib import Path
import json
import sys
import subprocess
from scipy.io import netcdf_file

TRAIN=(41001,41010,41040,42001,42040,44008,44011,46001,46005,46013,46026,46059,51001,51004)
BLIND=(41002,42058,46042,46061,51002)
ADDITIONAL=(41043,41044,42002,42003,44005,44018,46002,46006,46035,46066,46072)
BASE='https://dods.ndbc.noaa.gov/thredds/fileServer/data/stdmet'
GROUPS={'development':(TRAIN,2022),'time':(TRAIN,2023),'space':(BLIND,2023)}
EXTRA={**{f'primary{y}':(TRAIN,y) for y in (2020,2021,2024)},
       **{f'additional{y}':(ADDITIONAL,y) for y in (2022,2024,2023)}}

def fetch(path,n,year):
    filename=f'{n}h{year}.nc'
    url=f'{BASE}/{n}/{filename}'
    target=path/filename
    if not target.is_file():
        temp=target.with_suffix('.partial')
        proc=subprocess.run(['curl','-sfSL','--max-time','55','--retry','2','--retry-delay','1',
            '-w','%{response_code}',url,'-o',str(temp)],text=True,capture_output=True)
        if proc.returncode:
            temp.unlink(missing_ok=True)
            return dict(name=filename,status=proc.stdout,unavailable=True)
        temp.replace(target)
    with netcdf_file(str(target),'r',mmap=False) as ds:
        assert ds.station.decode()==str(n)
        assert 'NOAA National Data Buoy Center' in ds.institution.decode()
        return dict(name=filename,sha256=sha256(target.read_bytes()).hexdigest(),
                    station=n,year=year,site=ds.comment.decode().strip(),
                    lat=float(ds.variables['latitude'][:].item()),
                    lon=float(ds.variables['longitude'][:].item()),
                    rows=len(ds.variables['time'][:]))

if __name__=='__main__':
    root=Path(sys.argv[1])
    root.mkdir(exist_ok=True,parents=True)
    records={}
    group=EXTRA if sys.argv[2:]==["--extra"] else GROUPS
    for name in group:
        ids,year=group[name]
        records[name]=[]
        for n in ids:
            row=fetch(root,n,year)
            print(row['name'],row.get('rows',row.get('status')),file=sys.stderr,flush=True)
            records[name].append(row)
    print(json.dumps(records,indent=1,allow_nan=False))
