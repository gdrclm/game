"""Build the exact replay evidence for two independent worlds of the same version."""
from pathlib import Path
import gzip
import json
import hashlib
import sys
from root_import_tests import validate
from run_candidate import node,seed32,VERSION

LAYERS={'phase2InputBundle','phase2RecordBindingLayer','pressureFieldPackage',
        'environmentalRhythmPackage','pressureSummaryOutput','rhythmSummaryOutput','validationReport'}


def read(f):
    return json.loads(f.read_bytes())


def layout(folder,stamp,engine,handoff):
    seed=seed32(stamp['seed'])
    assert stamp['algorithm']==VERSION and stamp['file']=='world.json.gz'
    data=engine['data']
    assert data['seed']==seed and data['status']=='pass' and data['exported']
    assert data==read(folder/f'profile-root-{seed}.json')
    assert set(data['hashes'])==LAYERS
    checks=data['hashes']|{'exportResult':engine['exportDigest']}
    expected={f'profile-root-{seed}-{k}.gz':v for k,v in checks.items()}
    expected['world.json.gz']=stamp['sha256']
    assert (folder/'world.json.gz').stat().st_size==stamp['stored']
    for name in ('view.json','places.json','view.json.gz'):
        assert (folder/name).is_file()==handoff,name
    if handoff:
        view=read(folder/'view.json')
        assert view['root']==dict(seed=seed,algorithm=VERSION,packet=data['packet'],physical=stamp['physical'])
        assert (folder/'view.json.gz').stat().st_size==view['stored']
        expected['view.json.gz']=view['sha256']
    assert set(expected)=={k.name for k in folder.glob('*.gz')},'unexpected archive set'
    return expected


def pair(first,second,stamp,engine,handoff):
    assert first.resolve()!=second.resolve()
    expected=layout(first,stamp,engine,handoff)
    assert layout(second,stamp,engine,handoff)==expected
    for name,checksum in expected.items():
        with gzip.open(first/name) as a,gzip.open(second/name) as b:
            h=hashlib.sha256()
            while True:
                block=a.read(1<<20)
                assert block==b.read(1<<20),name
                if not block:
                    break
                h.update(block)
        assert h.hexdigest()==checksum,name
    if handoff:
        for name in ('view.json','places.json','assessment.json','admission.json'):
            assert (first/name).read_bytes()==(second/name).read_bytes(),name
        assert read(first/'assessment.json')['status']=='accepted'
        places=read(first/'places.json')
        assert places['view']==read(first/'view.json') and places['root']==stamp
    return expected


def delivery(first,cold,result):
    active='places' in result
    assert ('view' in result)==active
    if active:
        assert result['view']==read(cold/'view.json')
        contents=(cold/'places.json').read_bytes()
        assert len(contents)==result['places']['bytes']
        assert hashlib.sha256(contents).hexdigest()==result['places']['sha256']
        assert result['places']['version']==json.loads(contents)['version']
    stamp=read(first/'world.json')
    assert stamp==read(cold/'world.json')
    assert all(result[k]==v for k,v in stamp.items())
    for name in ('engine','strategy'):
        assert read(first/(name+'.json'))==read(cold/(name+'.json'))
    engine=read(cold/'engine.json')
    assert engine['data']['validationSignature']==result['report']
    assert result['packet']==engine['data']['packet']
    return pair(first,cold,stamp,engine,active)


def receipt(first,cold):
    result=read(cold/'import.json')
    files=delivery(first,cold,result)
    return dict(imported=result,uncompressed=files,engineAndStrategyEqual=True,
        tests=validate(first,cold),wire=node('root_wire_tests',first,cold),
        pipeline=read(cold/'cost.json'),engine=read(cold/'costEngine.json'),restore=read(cold/'costImport.json'))


if __name__=='__main__':
    print(json.dumps(receipt(*map(Path,sys.argv[1:])),indent=1,allow_nan=False))
