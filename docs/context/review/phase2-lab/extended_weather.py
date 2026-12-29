"""Use the identical measurement contract outside the development pair."""
from pathlib import Path
import sys
import json
from weather_source import read,E,transfer


def cases():
    staged={}
    for i,(r,c) in enumerate(zip(read(E/'extended-air.json'),read(E/'extended-chain.json'),strict=True)):
        assert c['origin']==r['origin'] and c['trial']==10+i
        staged[c['trial']]=((r,c['environment'],c['shores'],c['physics']),c['bearing'],r['weather'])
    return staged


if __name__=='__main__':
    items=cases()
    print(json.dumps(transfer(Path(sys.argv[1]),items,list(items)),indent=1,allow_nan=False))
