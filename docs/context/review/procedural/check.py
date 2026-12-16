"""Regenerate all sources, plus one pre-addressed input outside the atlas."""
from pathlib import Path
import gzip
import json
import subprocess
import sys
import numpy as np
from precursor import KEYS, HERE, VERSION, generate, digest
from verify import verify

folder = Path(sys.argv[1])
# Only an initial-state control, independent of any outcome or coastline.
seed = int(digest((VERSION+'/holdout').encode())[:8],16)
assert seed not in {k['seed'] for k in KEYS}
js = """
const {worldgenPhase0:p}=require('../../../../js/worldgen/foundation/node.cjs').loadWorldGen();
console.log(p.createPhase0World(+process.argv[1],{},p.causalStreams.version).worldSubSeedMap.macroGeographySeed);
"""
macro = int(subprocess.check_output(['node','-e',js,str(seed)],cwd=HERE))
KEYS.append(dict(seed=seed,causal=dict(macroSeed=macro)))
out = []
for i in [0,1,2,3,len(KEYS)-1]:
    seed = KEYS[i]['seed']
    b, proof = generate(folder,i)
    if i < 4:
        a = np.load(folder/f'{seed}-origin.npz')
        assert verify(folder,i)['checks'] == proof
    else:
        a, other = generate(folder,i)
        assert proof == other
    for k in b:
        assert np.array_equal(a[k],b[k])
    # Persistent forward ancestry. Recover the exact two destination parcels
    # per cell by using the stored slip, without shipping the analogue library.
    parent = b['parent'].astype('<u2').tobytes()
    with (folder/f'{seed}.parents.gz').open('wb') as f:
        f.write(gzip.compress(parent,mtime=0))
    out.append(dict(seed=seed,macro=KEYS[i]['causal']['macroSeed'],rawParentsSHA256=digest(parent),
                    rawStocksSHA256=digest(b['layer'].astype('<f8').tobytes()),
                    zeroLayers=(b['layer'][:,::2]==0).sum(0).tolist(),
                    repeat=True,holdout=proof if i>=4 else None))
print(json.dumps(out,indent=1))
