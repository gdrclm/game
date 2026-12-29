"""Build the same cascade for an independent coupled world. Resume only from authenticated receipts."""
import json
from pathlib import Path
import sys
from marine_environment import cascade
from marine_seal import prefix,payloads,E,read,Planet,bind
from bearing_source import remap
from extended_air import COHORT,MODE


def extend(out,p,row,j):
    s=row['seed']
    if (s!=COHORT[j] or row['mode']!=MODE or row!=read(E/'extended-air.json')[j]):
        raise ValueError('unconfirmed extension')
    def resume(root,physical,before,original,key):
        expected=read(E/'extended-chain.json')[j]
        live=prefix(before,expected,original)
        bind(physical,root,original)
        base=root/original['mode']/'bound'
        for stage in live:
            payloads(base,s,stage,before[stage])
    answer=cascade(out,p,row,10+j,None,resume)
    base=out/row['mode']/'bound'
    for k in ('access','environment','scope','shores','front','mouth','physics'):
        payloads(base,s,k,answer[k])
    answer['bearing']=remap(out,p,row,answer['environment'],answer['shores'],answer['physics'])
    return answer


def series(out):
    p=Planet()
    cases=read(E/'extended-air.json')
    assert [v['seed'] for v in cases]==list(COHORT)
    return [extend(out,p,v,i) for i,v in enumerate(cases)]


if __name__=='__main__':
    print(json.dumps(series(Path(sys.argv[1])),indent=1,allow_nan=False))
