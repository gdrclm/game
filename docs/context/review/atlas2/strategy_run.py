"""Measure the linked terminal checkpoint and replay geographic supports."""
from pathlib import Path
import json
import sys
import time
import numpy as np
from pin import PAIRS, SHAPE, digest
from sphere import Planet
from observations import ORDER, LAB
from geology import build
from region import refine
from strategy import measure


def run(p, source, folder, index):
    start = time.monotonic()
    world = PAIRS[index]['integrated']
    seed = world['seed']
    log = json.loads((folder/f'{seed}.json').read_bytes())
    original = build(p,source,index)
    assert log['geology']==original['report']
    with np.load(folder/f'{seed}.npz') as packet:
        identity = json.loads(str(packet['identity']))
        assert identity==log['identity'] and identity['mesh']==p.hash
        assert identity['seed']==seed==packet['seed'] and identity['streams']==world['streams']
        assert identity['version']==LAB and identity['terrain']==log['geology']['z']
        assert log['observationHash']==digest(*(packet[key] for key in ORDER))
        assert np.array_equal(p.neighbors,packet['neighbors']) and p.area==packet['area']
        data = {k:packet[k].reshape(SHAPE) for k in ('z','q','bed','owners','uplift')}
        for k,field in data.items():
            assert np.array_equal(original[k],field)
        regional = refine(p,data)
        assert np.array_equal(regional['ids'],packet['fineIds'])
        assert np.array_equal(regional['z'],packet['fineZ'])
        assert digest(regional['ids'],regional['z'])==log['regional']
        lake = packet['lake'][-1].reshape(SHAPE)
        assert np.isfinite(lake).all() and (lake>=0).all()
        wet = (lake>0)|(data['z']<=0)
        assert np.array_equal(wet,packet['wetFraction'][-1].reshape(SHAPE))
    report,masks = measure(p,data['z'],data['q'],wet.astype(float),regional)
    report.update(identity=identity,seed=seed,regionalHash=log['regional'],
                  observationHash=log['observationHash'],lakeCells=int((lake>0).sum()),
                  maskHash=digest(*masks.values()))
    text = json.dumps(report,allow_nan=False,indent=1)+'\n'
    (folder/f'{seed}-strategy.json').write_text(text)
    np.savez_compressed(folder/f'{seed}-strategy.npz',**masks)
    print(seed,folder.name,round(time.monotonic()-start,3),[x['actual'] for x in report['tests']],
          report['usefulness']['score'],report['reasons'],flush=True)


if __name__=='__main__':
    source,destination = map(Path,sys.argv[1:3])
    p = Planet()
    for arg in sys.argv[4:]:
        run(p,source,destination/sys.argv[3],int(arg))
