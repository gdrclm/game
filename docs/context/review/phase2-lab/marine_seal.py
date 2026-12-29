"""Authenticate saved stages before resuming the five pinned physical interventions."""
from hashlib import sha256
from copy import deepcopy
from pathlib import Path
import sys
import json
from physical_access import E,read,content,unpack,bind,Planet
from proof4 import fingerprint

STAGES=('access','environment','scope','shores','front','mouth','physics')
META=('seed','origin','mode','trial')


def prefix(before,expected,row):
    live=tuple(k for k in STAGES if k in before)
    if (not live or live!=STAGES[:len(live)] or set(before)!=set(live+META)
           or any(before[k]!=expected[k] for k in before)
           or any(row[k]!=before[k] for k in META[:3])):
        raise ValueError('incompatible marine stage or gap')
    return live


def payloads(base,s,stage,item):
    # JSON receipts address bytes, arrays address dtype, shape and values.
    def raw(name,expected):
        if sha256((base/f'{s}-{name}.json').read_bytes()).hexdigest()!=expected:
            raise ValueError('unbound '+name)
    def array(name,expected):
        if content(unpack(base/f'{s}-{name}.npz'))!=expected:
            raise ValueError('unbound '+name)
    if stage=='access':
        array('access',item['fields'])
        if item!=read(base/f'{s}-access.json'):
            raise ValueError('unbound record')
    elif stage=='environment':
        raw('environment',item['input'])
        raw('water',item['support'])
        array('grid',item['coordinates'])
        array('local',item['local'])
        array('seas',item['certificate']['seas'])
    elif stage=='scope':
        raw('intersections',item['pairs']['sha'])
        raw('exposure',item['dry']['sha'])
    elif stage=='shores':
        raw('coast',item['sha'])
        array('coast',item['observations'])
        array('berths',item['source'])
    elif stage=='front':
        raw('front',item['sha'])
    elif stage=='mouth':
        raw('mouth',item['sha'])
        array('mouth',item['signature'])
    elif stage=='physics':
        raw('physics',item['sha'])
        array('physics',item['measure'])
    else:
        raise ValueError('unknown stage')


def authenticate(out,p,before,row,key):
    expected=read(E/'marine-cascades.json')[key]
    if read(E/'marine-column.json')[key]!=row:
        raise ValueError('unbound marine source')
    live=prefix(before,expected,row)
    bind(p,out,row)
    base=out/row['mode']/'bound'
    for k in live:
        payloads(base,row['seed'],k,before[k])


def tests(out):
    result=[]
    p=Planet()
    for i,(r,v) in enumerate(zip(read(E/'marine-column.json'),read(E/'marine-cascades.json'),strict=True)):
        base=out/r['mode']/'bound'
        s=r['seed']
        c=read(base/f'{s}-chain.json')
        assert c==v
        authenticate(out,p,c,r,i)
        checks=[]
        for j,k in enumerate(STAGES):
            x={name:v[name] for name in META+STAGES[:j+1]}
            assert len(prefix(x,c,r))==j+1
            invalid=deepcopy(x)
            invalid[k]['origin']='stale'
            try:
                prefix(invalid,c,r)
            except ValueError:
                checks.append(k)
            else:
                raise RuntimeError(k)
            broken=deepcopy(v[k])
            if k=='scope':
                broken['dry']['sha']='stale'
            else:
                broken[dict(access='fields',environment='support',shores='observations',
                            mouth='signature',physics='measure').get(k,'sha')]='stale'
            try:
                payloads(base,s,k,broken)
            except ValueError:
                checks.append(k+' payload')
            else:
                raise RuntimeError(k+' payload')
        for k in STAGES[:-1]:
            try:
                prefix({n:t for n,t in c.items() if n!=k},c,r)
            except ValueError:
                checks.append(k+' gap')
            else:
                raise RuntimeError(k+' gap')
        result.append(dict(trial=i,seed=s,source=fingerprint(v),negative=checks))
        print(s,i,len(checks),file=sys.stderr,flush=True)
    return result


if __name__=='__main__':
    print(json.dumps(tests(Path(sys.argv[1])),indent=1,allow_nan=False))
