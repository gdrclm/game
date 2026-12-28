"""Check the wind experiment without reconstructing the archived worlds or re-fitting the tree."""
from pathlib import Path
import numpy as np
import tempfile
import sys
import json
from wind_clock import E,read,content,controls,align,samples,LEVELS,VERSION,YEAR,WIDTH
from wind_law import unpack,law,draw,FEATURE_NAMES,TRAIN
from wind_moments import moments
from physical_access import states,bind,Planet


def blind():
    laws=read(E/'wind-law.json')
    moments=read(E/'wind-moments.json')
    assert laws['hash']==moments['law'] and laws['train']==moments['source']
    assert list(FEATURE_NAMES)==laws['features'] and all(i>0 for i in laws['splits'])
    assert tuple(r['year'] for r in laws['train'])==TRAIN
    assert laws['population'][0]>=laws['minimum'] and laws['rows']==2*96*64*36
    assert laws['negative']==7 and laws['speedError']<=.05 and laws['pressureError']<=.1/24.5
    assert read(E/'wind-load.json')['negative']==3
    for stage,years in [('test',[2021,2018]),('independent',[2017])]:
        a=read(E/f'wind-law-{stage}.json')
        b=read(E/f'wind-block-{stage}.json')
        for year,r,v in zip(years,a,b,strict=True):
            assert year not in TRAIN and year==r['year']==v['year']
            assert r['hash']==v['hash'] and r['hash'] not in [w['hash'] for w in laws['train']]
            assert v['law']==r['law']==laws['hash'] and v['source']==moments['hash']
            assert v['sectors']['sea']['block']['n']==36*v['sectors']['sea']['year']['n']
            assert r['intervention']['restored'] and r['slots']==8192*YEAR
            for name in ('sea','coast','sector','land','mixed'):
                a1=v['sectors'][name]['year']
                a2=r['measures'][name]['peak']['year']
                assert a1['observed']==a2['observed'] and a1['n']==a2['n']
                assert a1['rmse']<a1['constantError']
            if year==2017:
                z=r['measures']['sector']
                assert [z[t]['storm']['count'] for t in ('observed','generated')]==[13,40]
                north=v['tails']['north']['sea']['year']
                assert north['rmse']>north['constantError']
    return laws,moments


def raw(out,seal,row,trial,p,table,M):
    m,x,obs,_,f,atm,clock=bind(p,out,row)
    s=m['seed']
    path=out/m['mode']
    grid=unpack(path/f'{s}-wind-load.npz')
    assert content(grid)==trial['evidence']
    for k in ('peak','sd','gale','storm'):
        assert np.array_equal(grid[k],M[k][grid['leaf']])
    raw=unpack(path/f'{s}-six-hour.npz')
    assert content(raw)==seal['weather']
    b=raw['bins']
    wet=x['z']<=0
    assert b.shape==(len(wet),YEAR) and b.dtype==np.uint16
    assert b.max()<table['cdf'].shape[1]
    t=np.unpackbits(f['tick'][:,2],axis=1,bitorder='little').astype(bool)
    n=m['steps']
    e=align(t[:,wet],n)
    assert seal['liquidUnits']==int(e.sum()) and seal['clock']==content(dict(visible=e))
    assert not t[:,~wet].any()
    assert [samples((b[wet]+.5)*.1,e,n,k) for k in LEVELS]==seal['episodes']


def check(out=None):
    if not __debug__:
        raise RuntimeError('checks require assertions')
    a,m=blind()
    record=read(E/'wind-clock.json')
    assert controls()==record['controls']
    native=read(E/'wind-native.json')
    transfer=read(E/'wind-transfer.json')
    assert transfer['law']==a['hash'] and transfer['moments']==m['hash']
    directory=E.parent/'calibration'
    compiled=law(directory)
    moments(directory,compiled)
    with tempfile.TemporaryDirectory() as d:
        path=Path(d)
        np.savez(path/'wind-law.npz',counts=compiled['counts'])
        np.savez(path/'wind-moments.npz',peak=np.zeros(len(compiled['counts'])))
        for run in (lambda:law(path),lambda:moments(path,compiled)):
            try:
                run()
            except ValueError:
                continue
            raise AssertionError('unbound weather table')
    if out:
        p=Planet()
        table=law(out)
        M,_=moments(out,table)
        for k,r in [(-1,0.),(len(M['peak']),1.),(0,np.nan),(0,-.1),(0,1.1)]:
            try:
                draw(table,np.array([k]),np.full((1,WIDTH),r))
            except ValueError:
                continue
            raise AssertionError('malformed rank or donor')
    for s,c,t,v in zip(states()[:2],record['worlds'],native,transfer['worlds'],strict=True):
        assert c['seed']==s['seed']==t['seed']==v['seed']
        assert c['version']==VERSION and c['physical']==s['origin']==t['origin']
        assert c['ledger']==s['ledger'] and s['surface']==t['surface'] and s['source']==t['clock']
        assert c['law']==t['law']==a['hash'] and t['moments']==m['hash']
        assert v['source']==t['signature'] and t['evidence']==c['climate']
        assert c['W']==t['W'] and c['streams']==t['streams'] and c['slots']==YEAR
        assert t['water']['cells']==c['waterCells'] and c['liquidUnits']==t['water']['liquid']*WIDTH
        assert c['restored']>0 and c['intervention']['restored']
        assert all(w['response'] and w['changed']>=w['response'] for w in c['intervention']['probes'].values())
        for part in ('water','land'):
            b=t[part]
            assert v[part]['off']==b['remote'] and v[part]['missing']==b['missing']
            assert v[part]['beyond']==b['outside'] and v[part]['changed']==0
        assert t['water']['missing']==0 and t['water']['remote']>t['water']['blocks']/2
        for event in c['episodes']:
            assert 0<event['openUnits']<event['quarterUnits']<=event['exceed']*c['n']
            assert event['openUnits']!=event['shiftedUnits']
        if out:
            raw(out,c,s,t,p,table,M)
    return dict(years=3,features=len(a['features']),worlds=len(native),classes=len(LEVELS),
        rejectedTables=2,clockTests=len(record['controls']['align']),rankNegatives=5 if out else None)


if __name__=='__main__':
    print(json.dumps(check(Path(sys.argv[1]) if len(sys.argv)>1 else None)))
