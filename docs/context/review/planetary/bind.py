"""One physical identity per world. Produce geography and Phase 1/2 receipts."""
import json,sys,subprocess
from pathlib import Path
import numpy as np
from geography import measure
from pin import PAIRS
from sphere import Planet
from pin import SHAPE
from transport import digest

HERE=Path(__file__).resolve().parent


def read(f):
    return json.loads(f.read_bytes())


def run(p,d,t,i):
    w=PAIRS[i]['integrated']
    seed=str(w['seed'])
    src=d/'causal-slip'
    for mode in ['planet','fast']:
        path=t/mode/(seed+'.npz')
        log=read(path.with_suffix('.json'))
        assert log['mode']==mode
        receipt=subprocess.check_output([sys.executable,str(HERE/'consumers.py'),str(path),str(src)])
        dest=t/'bindings'
        dest.mkdir(exist_ok=True)
        assert json.loads(receipt)['checkpoint']['identity']==log['identity']
        (dest/(seed+'-'+mode+'.json')).write_bytes(receipt)
    with np.load(t/'planet'/(seed+'.npz')) as file:
        z,down=[file[k].reshape(SHAPE) for k in ('z','down')]
        assert np.array_equal(file['neighbors'],p.neighbors)
    dest,time=p.drainage(z)
    assert np.array_equal(dest,down)
    log=read(t/'planet'/(seed+'.json'))
    assert log['flow']['drainage']==digest(dest,time)
    survey=measure(p,z,down,src,i)
    old=read(src/'i'/(seed+'-result.json'))
    assert old['status']==w['status'] and old['imported']==w['imported']
    assert old['admission']['eligible']==survey['control']['eligible']
    assert old['admission']['reasons']==survey['control']['reasons']
    survey.update(mesh=p.hash,terrain=log['identity']['terrain'],legacyStatus=old['status'],
                  previousImport=old['imported'])
    (t/'bindings'/(seed+'-admission.json')).write_text(json.dumps(survey,allow_nan=False,indent=1)+'\n')
    print(seed,old['status'],survey['eligible'],survey['reasons'],flush=True)


if __name__=='__main__':
    p=Planet()
    d,t=map(Path,sys.argv[1:3])
    for i in sys.argv[3:]:
        run(p,d,t,int(i))
