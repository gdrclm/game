"""Pin exact treatment domains independently of wetness and RH."""
import numpy as np
from pathlib import Path
import hashlib,json,sys
from carrier import HERE
from worlds import PAIRS


if __name__=='__main__':
    pins={}
    for pair in PAIRS:
        seed=str(pair['integrated']['seed'])
        criteria=np.load(Path(sys.argv[1])/'wall'/(seed+'.npz'))['demand']>0
        pins[seed]=hashlib.sha256(criteria.astype('uint8').tobytes()).hexdigest()
    print(json.dumps(pins,indent=1))
