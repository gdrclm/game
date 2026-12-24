"""Independent year. Never expand training or fit on this source."""
import json
from pathlib import Path
import numpy as np
import sys
import arco
import ice
from blocks import make

HERE=Path(__file__).parent/'evidence'


def verify(root,enroll=False):
    year=2018
    for name,get,folder in [('arco',arco.fetch,'era'),('ice',ice.fetch,'ice')]:
        path=HERE/(name+'-2018.json')
        data=get(root/folder,dates=(year,))
        if name=='arco':
            t=arco.field(root/folder,data,year,'time/3')
            first=arco.start(year)-3*len(t)
            assert first>=0 and np.array_equal(t[first:first+arco.SAMPLES],
                    6*(arco.start(year)+np.arange(arco.SAMPLES)))
        if enroll and not path.exists():
            with path.open('x') as f:
                print(json.dumps(data,sort_keys=True,indent=1),file=f)
        if data!=json.loads(path.read_text()):
            raise ValueError('independent source changed')
    return make(root,year,'-2018')


if __name__=='__main__':
    print(json.dumps(verify(Path(sys.argv[1]),'--enroll' in sys.argv),indent=1,allow_nan=False))
