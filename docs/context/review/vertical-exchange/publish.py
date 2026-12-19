"""Issue a wire checkpoint only after checking floating-point endpoint errors."""
import sys,json,math,hashlib
from pathlib import Path


def round_endpoint(packet):
    count=0
    for season in packet['seasons']:
        values=season['data']['saturation']
        for k,r in enumerate(values):
            if r>1:
                if r!=math.nextafter(1.,math.inf):
                    raise ValueError('not a single rounding unit')
                values[k]=1.
                count+=1
    return count


def publish(t,i,again=False):
    v=Path(__file__).resolve().parent
    pair=json.loads((v.parent/'procedural/results.json').read_bytes())['pairs'][i]
    seed=str(pair['integrated']['seed'])
    suffix='2' if again else ''
    data=(t/('obs'+suffix)/(seed+'.json')).read_bytes()
    record=json.loads((t/('repeat-v' if again else 'wall-v')/(seed+'.json')).read_bytes())
    original=record['checkpoint']
    assert hashlib.sha256(data).hexdigest()==original['sha256']
    packet=json.loads(data)
    assert packet['identity']==original['identity']
    count=round_endpoint(packet)
    out=t/('published'+suffix)
    out.mkdir(exist_ok=True)
    data=json.dumps(packet,separators=(',',':'),allow_nan=False).encode()
    pin=dict(identity=original['identity'],sha256=hashlib.sha256(data).hexdigest())
    (out/(seed+'.json')).write_bytes(data)
    (out/(seed+'-pin.json')).write_text(json.dumps(pin,indent=1)+'\n')
    print(seed,count,pin['sha256'])


if __name__=='__main__':
    for i in sys.argv[3:]:
        publish(Path(sys.argv[1]),int(i),sys.argv[2]=='repeat')
