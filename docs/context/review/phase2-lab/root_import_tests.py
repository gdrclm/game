"""Seed, header and persisted-file negative controls for exact replay. Do not edit the source run."""
import gzip
import json
from pathlib import Path
import sys
import tempfile
from import_candidate import check_header,compare,VERSION,restore


def validate(origin,repeated):
    info=json.loads((origin/'world.json').read_text())
    seed=info['seed']
    output=origin/'world.json.gz'
    other=repeated/'world.json.gz'
    rejected=[]
    def reject(k,op,*args):
        try:
            op(*args)
        except (ValueError,FileExistsError,EOFError,gzip.BadGzipFile):
            rejected.append(k)
            return
        raise AssertionError(k)

    check_header(output,seed,VERSION)
    compare(output,other)
    reject('other generator',check_header,output,seed,'worldgen-v1-causal-streams')
    reject('wrong seed',check_header,output,seed^1,VERSION)
    reject('negative',check_header,output,-1,VERSION)
    reject('outside uint32',check_header,output,2**32,VERSION)
    reject('existing directory',restore,output,origin,seed,VERSION)
    with tempfile.TemporaryDirectory() as test:
        bad=Path(test)/'bad.gz'
        with gzip.open(output,'rb') as src:
            raw=src.read()
        # Decompression and the compared world are both exact, including the final byte.
        for k,b in [('truncated',raw[:-1]),('extra',raw+b' '),
                    ('status',raw.replace(b'"finalStatus":"pass"',b'"finalStatus":"fail"',1)),
                    ('land',raw.replace(b'"continents":',b'"continente":',1)),
                    ('role',raw.replace(b'"regionId":',b'"regionID":',1)),
                    ('route',raw.replace(b'"routeId":',b'"routeID":',1)),
                    ('profile',raw.replace(b'"worldSubSeedMap":',b'"worldSubSeedMAP":',1)),
                    ('pressure',raw.replace(b'"pressureSignals":',b'"pressureSignaLs":',1)),
                    ('rhythm',raw.replace(b'"rhythmSignals":',b'"rhythmSignaLs":',1))]:
            assert b!=raw,k
            bad.write_bytes(gzip.compress(b,compresslevel=1,mtime=0))
            check_header(bad,seed,VERSION)
            reject(k,compare,bad,other)
        bad.write_bytes(output.read_bytes()[:-3])
        reject('bad gzip',compare,bad,other)
    return dict(seed=seed,version=VERSION,canonical=info['sha256'],negative=rejected)


if __name__=='__main__':
    print(json.dumps(validate(*map(Path,sys.argv[1:])),indent=1))
