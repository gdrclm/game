"""Refuse an incoherent receipt, a forged mask or a changed consumer input."""
import sys,json,subprocess,tempfile
from pathlib import Path
from carrier import HERE


def check(src,tmp):
    seed='2027808484'
    for mode in ('seed','signature','mask','wet','rh'):
        with tempfile.TemporaryDirectory() as name:
            d=Path(name)
            receipt=json.loads((tmp/'wall'/(seed+'.json')).read_bytes())
            payload=json.loads((tmp/'wall'/(seed+'-fields.json')).read_bytes())
            if mode=='seed':
                receipt['info']['seed']+=1
                payload['info']['seed']+=1
            if mode=='signature':
                payload['signature']='invalid'
            if mode=='mask':
                v=payload['valid']
                i,j=v.index(False),v.index(True)
                v[i],v[j]=v[j],v[i]
            if mode in ('wet','rh'):
                i=payload['valid'].index(False)
                payload[mode][i]=1-payload[mode][i]
            (d/(seed+'.json')).write_text(json.dumps(receipt))
            (d/(seed+'-fields.json')).write_text(json.dumps(payload))
            child=subprocess.run(['node',HERE/'partial.cjs',src,d,d/'pass','0'],text=True,capture_output=True)
            assert child.returncode and 'ERR_ASSERTION' in child.stderr and not (d/'pass').exists(),mode
            print(mode,'rejected')


if __name__=='__main__':
    check(*map(Path,sys.argv[1:]))
