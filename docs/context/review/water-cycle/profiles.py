"""Extract T and p only. No spatial field is imported from Earth."""
from pathlib import Path
import hashlib,json,sys
import numpy as np

def extract(folder):
    result={}
    for key in ['t','ms','mw','ss','sw']:
        path=folder/f'afgl{key}.dat'
        rows=np.loadtxt(path,usecols=[0,1,2])[::-1][:21]
        assert np.array_equal(rows[:,0],np.arange(21))
        result[key]=dict(sha256=hashlib.sha256(path.read_bytes()).hexdigest(),
                         hPa=rows[:,1].tolist(),K=rows[:,2].tolist())
    return result

if __name__=='__main__':
    print(json.dumps(extract(Path(sys.argv[1])),indent=1))
