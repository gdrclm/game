"""Refuse stale input before compiling the generator or writing new packages."""
from pathlib import Path
import tempfile,subprocess,json,sys
home=Path(__file__).resolve().parent
src=Path(sys.argv[1]).resolve()
seed='2027808484'
with tempfile.TemporaryDirectory() as name:
    d=Path(name)
    for mode in ('seed','signature','wet','rh'):
        record=json.loads((src/(seed+'.json')).read_bytes())
        payload=json.loads((src/(seed+'-fields.json')).read_bytes())
        if mode=='seed':
            record['info']['seed']+=1
            payload['info']['seed']+=1
        elif mode=='signature':
            payload['signature']='invalid'
        else:
            payload[mode][0]=1-payload[mode][0]
        (d/(seed+'.json')).write_text(json.dumps(record))
        (d/(seed+'-fields.json')).write_text(json.dumps(payload))
        job=subprocess.run(['node',home/'integrate.cjs',Path(sys.argv[2]).resolve(),d,d/'out','0'],
                           capture_output=True,text=True)
        assert job.returncode and 'ERR_ASSERTION' in job.stderr and not (d/'out').exists(),mode
        print(mode,'rejected')
